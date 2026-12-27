#include "board.h"
#include "poll.h"
#include <stdio.h>

static const device_config stations[] = {
    /* station, function, start, count; period, timeout, retries, offline rounds */
    {{1, 4, 0, 2}, 1000, 200, 1, 3}, /* Zhongsheng, manual 2.1 */
    {{2, 4, 0, 2}, 1000, 200, 1, 3}  /* Python simulator */
};
#define COUNT (sizeof stations / sizeof stations[0])
static device devices[COUNT];
static uint8_t rx[256];
static char line[960];
#ifdef GATEWAY_STAGE4
static unsigned boot_hi, boot_lo;
#endif

static char *hex(char *out, const uint8_t *bytes, size_t len)
{
    const char digits[] = "0123456789ABCDEF";
    while (len--) {
        *out++ = digits[*bytes >> 4];
        *out++ = digits[*bytes++ & 15];
    }
    *out = 0;
    return out;
}

static void run(device *d, unsigned seq)
{
    static const poll_result status[] = {
        POLL_OK, POLL_TX, POLL_UART, POLL_OVERFLOW, POLL_DEADLINE
    };
    size_t n;
    enum link_status link = board_exchange_timed(d->tx, rx, &n, d->config->timeout_ms);
    uint32_t now = board_ms();
    poll_complete(d, now, status[link], rx, n);
    const snapshot *s = &d->data;
#ifdef GATEWAY_STAGE7
    extern void net_snapshot(unsigned, const snapshot *);
    if (!d->retry_pending) net_snapshot(d->config->query.station, s);
#endif
    char *p = line;
#ifdef GATEWAY_STAGE4
    p += sprintf(p, "S4 %08X%08X ", boot_hi, boot_lo);
#else
    p += sprintf(p, "S3 ");
#endif
    p += snprintf(p, sizeof line - (size_t)(p - line),
        "seq=%u ms=%u id=%u try=%u done=%u result=%s ex=%02X state=%u "
        "fail=%u valid=%u temp=%d rh=%u age=%u cost=%u max=%u errors=%u tx=",
        seq, (unsigned)now, (unsigned)d->config->query.station, (unsigned)d->attempt,
        (unsigned)!d->retry_pending, poll_name(d->result), (unsigned)d->exception,
        (unsigned)s->state, (unsigned)s->failures, (unsigned)s->valid,
        (int)s->temp_x10, (unsigned)s->rh_x10,
        (unsigned)(s->valid ? now - s->last_ok_ms : UINT32_MAX),
        (unsigned)(now - d->started), (unsigned)s->max_ms,
        (unsigned)s->errors[d->result]);
    p = hex(p, d->tx, 8);
    p += sprintf(p, " rx=");
    p = hex(p, rx, n);
#ifdef GATEWAY_STAGE4
    unsigned crc = rtu_crc16((const uint8_t *)line, (size_t)(p - line));
    p += sprintf(p, "*%04X", crc);
#endif
    *p++ = '\r';
    *p++ = '\n';
    *p = 0;
#ifdef GATEWAY_STAGE6
    extern void publish(const char *);
    publish(line);
#else
    board_log(line);
#endif
}

#ifdef GATEWAY_STAGE6
#include "FreeRTOS.h"
#include "task.h"
extern void acquisition_alive(void);
void acquisition(void *arg)
{
    (void)arg;
#else
int main(void)
{
    board_init();
#endif
    size_t cursor = 0;
    unsigned seq = 0;
    if (!poll_init(devices, stations, COUNT, board_ms())) {
        board_log("CONFIG ERROR\r\n");
        for (;;) board_feed();
    }
    for (;;) {
        device *d = poll_next(devices, COUNT, &cursor, board_ms());
        if (d) {
#ifdef GATEWAY_STAGE4
            if (seq == 0 || seq == UINT32_MAX) {
                boot_hi = (unsigned)board_session_word();
                boot_lo = (unsigned)board_session_word();
                seq = 0;
            }
#endif
            run(d, ++seq);
        }
#ifdef GATEWAY_STAGE6
        acquisition_alive();
        if (!d) vTaskDelay(1);
#else
        board_feed();
#endif
    }
}
