#include "board.h"
#include "mbtcp.h"
#include "FreeRTOS.h"
#include "task.h"
#include "net_support.h"
#include "lwip_comm.h"
#include "ethernetif.h"
#include "lwip/tcp.h"
#include "lwip/timeouts.h"
#include <string.h>

extern struct netif g_lwip_netif;
static snapshot latest[2];
static StaticTask_t control;
static StackType_t stack[1280];
static int ready;
static volatile uint32_t phy_status;
static volatile uint32_t phy_bsr;

/* PA2 is shared by USART2_TX and MDIO. Only the acquisition task calls
   this between exchanges with PG8 low. No HAL locks or indefinite waits. */
static int phy_read(unsigned reg, uint32_t *value)
{
    if (ETH->MACMIIAR & ETH_MACMIIAR_MB) return 0;
    ETH->MACMIIAR = ETH_MACMIIAR_CR_Div102 | (ETHERNET_PHY_ADDRESS << 11)
                  | (reg << 6) | ETH_MACMIIAR_MB;
    uint32_t start = DWT->CYCCNT;
    while (ETH->MACMIIAR & ETH_MACMIIAR_MB)
        if (DWT->CYCCNT - start >= SystemCoreClock / 5000u) return 0;
    *value = ETH->MACMIIDR & 0xffffu;
    return *value != 0xffffu;
}

static void read_link(void)
{
    uint32_t bsr, status;
    uint32_t saved = GPIOA->AFR[0];
    GPIOA->AFR[0] = (saved & ~(15u << 8)) | (GPIO_AF11_ETH << 8);
    int ok = phy_read(PHY_BSR, &bsr) && phy_read(PHY_BSR, &bsr) && phy_read(PHY_SR, &status);
    GPIOA->AFR[0] = saved;
    if (ok) {
        phy_status = status;
        phy_bsr = bsr;
    }
}

typedef struct {
    struct tcp_pcb *pcb;
    uint32_t touched;
    uint16_t used;
    uint8_t bytes[TCP_ADU_MAX];
} client;

static client clients[2];

void net_snapshot(unsigned id, const snapshot *sample)
{
    if (id < 1 || id > 2) return;
    if (ready && id == 1) read_link();
    taskENTER_CRITICAL();
    latest[id - 1] = *sample;
    taskEXIT_CRITICAL();
}

static void released(void *arg, err_t error)
{
    (void)error;
    if (arg) ((client *)arg)->pcb = NULL;
}

static err_t close_client(client *c, int force)
{
    struct tcp_pcb *pcb = c->pcb;
    c->pcb = NULL;
    tcp_arg(pcb, NULL);
    tcp_err(pcb, NULL);
    tcp_recv(pcb, NULL);
    if (!force && tcp_close(pcb) == ERR_OK) return ERR_OK;
    tcp_abort(pcb);
    return ERR_ABRT;
}

static int respond(client *c)
{
    snapshot copy[2];
    uint8_t reply[TCP_REPLY_MAX];
    taskENTER_CRITICAL();
    memcpy(copy, latest, sizeof(copy));
    uint32_t now = board_ms();
    taskEXIT_CRITICAL();
    size_t n = mbtcp_read(c->bytes, c->used, copy, now, reply);
    return n && tcp_write(c->pcb, reply, (u16_t)n, TCP_WRITE_FLAG_COPY) == ERR_OK;
}

static err_t receive(void *arg, struct tcp_pcb *pcb, struct pbuf *p, err_t err)
{
    client *c = arg;
    if (!p) return close_client(c, 0);
    int bad = err != ERR_OK;
    c->touched = board_ms();
    for (struct pbuf *q = p; q && !bad; q = q->next) {
        const uint8_t *src = q->payload;
        for (unsigned i = 0; i < q->len; ++i) {
            c->bytes[c->used++] = src[i];
            if (c->used < 6) continue;
            size_t total = mbtcp_size(c->bytes);
            if (!total) { bad = 1; break; }
            if (c->used == total) {
                if (!respond(c)) { bad = 1; break; }
                c->used = 0;
            }
        }
    }
    if (!bad) tcp_recved(pcb, p->tot_len);
    pbuf_free(p);
    if (bad) return close_client(c, 1);
    (void)tcp_output(pcb);
    return ERR_OK;
}

static err_t accept_client(void *arg, struct tcp_pcb *pcb, err_t err)
{
    (void)arg;
    if (!pcb || err != ERR_OK) return ERR_VAL;
    for (unsigned i = 0; i < 2; ++i) {
        client *c = &clients[i];
        if (c->pcb) continue;
        c->pcb = pcb;
        c->used = 0;
        c->touched = board_ms();
        tcp_arg(pcb, c);
        tcp_recv(pcb, receive);
        tcp_err(pcb, released);
        return ERR_OK;
    }
    tcp_abort(pcb);
    return ERR_ABRT;
}

/* Called before USART2 pin initialization and before the scheduler starts.
   Thereafter the acquisition task owns all PA2 switching. */
void net_boot(void)
{
    __HAL_RCC_GPIOD_CLK_ENABLE();
    if (lwip_comm_init() != 0) return;
    struct tcp_pcb *pcb = tcp_new();
    if (!pcb) return;
    if (tcp_bind(pcb, IP_ADDR_ANY, 502) != ERR_OK) { tcp_abort(pcb); return; }
    struct tcp_pcb *listener = tcp_listen(pcb);
    if (!listener) { tcp_abort(pcb); return; }
    tcp_accept(listener, accept_client);
    ready = 1;
}

static void service(void *arg)
{
    (void)arg;
    for (;;) {
        taskENTER_CRITICAL();
        uint32_t bsr = phy_bsr, sr = phy_status;
        taskEXIT_CRITICAL();
        if (bsr & PHY_LINKED_STATUS) {
            /* V3 YT8512C PHY status register 17, speed bit 14 and duplex bit 13. */
            uint32_t mode = ((sr & 0x4000u) ? ETH_MACCR_FES : 0u)
                          | ((sr & PHY_DUPLEX_STATUS) ? ETH_MACCR_DM : 0u);
            uint32_t cr = ETH->MACCR;
            if ((cr & (ETH_MACCR_FES | ETH_MACCR_DM)) != mode) {
                ETH->MACCR = cr & ~(ETH_MACCR_TE | ETH_MACCR_RE);
                (void)ETH->MACCR;
                ETH->MACCR = (cr & ~(ETH_MACCR_FES | ETH_MACCR_DM)) | mode;
                (void)ETH->MACCR;
            }
            if (!netif_is_link_up(&g_lwip_netif)) netif_set_link_up(&g_lwip_netif);
        } else if (netif_is_link_up(&g_lwip_netif)) {
            netif_set_link_down(&g_lwip_netif);
            for (unsigned i = 0; i < 2; ++i)
                if (clients[i].pcb) close_client(&clients[i], 1);
        }
        /* NO_SYS: a single owner handles receive, callbacks and timers. */
        for (unsigned i = 0; i < ETH_RXBUFNB; ++i) {
            if (g_eth_handler.RxDesc->Status & ETH_DMARXDESC_OWN) break;
            ethernetif_input(&g_lwip_netif);
        }
        sys_check_timeouts();
        for (unsigned i = 0; i < 2; ++i) {
            client *c = &clients[i];
            if (c->pcb && board_ms() - c->touched >= 30000)
                close_client(c, 1);
        }
        vTaskDelay(2);
    }
}

void net_start(void)
{
    if (ready) {
        TaskHandle_t h = xTaskCreateStatic(service, "net", 1280, NULL, 2, stack, &control);
        configASSERT(h);
    }
    board_log(ready ? "NET7 169.254.75.30:502\r\n" : "NET7 INIT ERROR\r\n");
}
