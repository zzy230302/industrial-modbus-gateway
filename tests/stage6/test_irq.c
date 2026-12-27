/* Drive production IRQ and receive loop with deterministic synthetic events. */
#include "../../firmware/stage6/rx_irq.c"
#include <stdio.h>

enum mode { NORMAL, SILENT, UART_ERROR, TOO_LONG, LATE, SPLIT, SEPARATE };
static enum mode scenario;
static uint32_t now_ms, steps;

uint32_t board_ms(void) { return now_ms; }

static void advance(uint32_t ms)
{
    now_ms += ms;
    DWT->CYCCNT += ms * (SystemCoreClock/1000);
}

static void event(uint32_t flags, uint8_t value)
{
    assert(enabled && !critical && uart.CR1 == 48);
    uart.SR = flags;
    uart.DR = value;
    USART2_IRQHandler();
}

static unsigned ulTaskNotifyTake(int clear, TickType_t timeout)
{
    assert(clear && !critical);
    if (!timeout) return 0;
    assert(++steps < 20);
    if (steps > 1) {
        assert(timeout == 1);
        advance(1);
        if (scenario == SPLIT && steps == 2) event(USART_SR_RXNE, 2);
        if (scenario == SEPARATE && steps == 4) event(USART_SR_RXNE, 3);
        return 0;
    }
    if (scenario == SILENT) { advance(timeout); return 0; }
    if (scenario == UART_ERROR) { event(USART_SR_ORE, 0); return 1; }
    if (scenario == TOO_LONG) {
        for (int i=0; i<257; ++i) event(USART_SR_RXNE, (uint8_t)i);
        return 1;
    }
    if (scenario == LATE) advance(timeout-1);
    event(USART_SR_RXNE, 1);
    advance(1);
    event(USART_SR_IDLE, 0);
    return 1;
}

static void check(enum mode test, enum link_status status, size_t count)
{
    uint8_t bytes[257] = {0};
    bytes[256] = 123;
    size_t n = 0;
    scenario = test;
    now_ms = UINT32_MAX-2;
    DWT->CYCCNT = UINT32_MAX-180000;
    steps = 0;
    assert(irq_receive(bytes, &n, 200) == status);
    assert(n == count && bytes[256] == 123 && !critical && !enabled && !uart.CR1);
    if (test == NORMAL || test == SEPARATE) assert(steps == 4 && bytes[0] == 1);
    if (test == SPLIT) assert(steps == 6 && bytes[1] == 2);
}

int main(void)
{
    check(NORMAL, LINK_OK, 1);
    check(SILENT, LINK_OK, 0);
    check(UART_ERROR, LINK_UART, 0);
    check(TOO_LONG, LINK_OVERFLOW, 256);
    check(LATE, LINK_DEADLINE, 1);
    check(SPLIT, LINK_OK, 2);
    check(SEPARATE, LINK_OK, 1);
    puts("PASS: 7 host IRQ scenarios, including wrap and buffer guard");
    return 0;
}
