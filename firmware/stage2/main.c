#include "board.h"
#include "rtu.h"
#include <stdio.h>

/* Zhongsheng manual 2.1 and tests/golden/zhongsheng.json */
static const rtu_query sensor = {1, 4, 0, 2};
static uint8_t tx[8], rx[256];
static char line[720];

static char *hex(char *out, const uint8_t *data, size_t n)
{
    const char digits[] = "0123456789ABCDEF";
    for (size_t i = 0; i < n; ++i) {
        *out++ = digits[data[i] >> 4];
        *out++ = digits[data[i] & 15];
    }
    *out = 0;
    return out;
}

static void poll_sensor(unsigned seq)
{
    static const char *const link_names[] = {"OK","TX","UART","OVERFLOW","DEADLINE"};
    static const char *const errors[] = {"OK","ARG","CAPACITY","TIMEOUT","TRUNCATED",
                                         "LENGTH","CRC","STATION","FUNCTION","EXCEPTION"};
    size_t n;
    uint16_t regs[2];
    uint8_t ex = 0;
    enum link_status link = board_exchange(tx, rx, &n);
    char *p = line + snprintf(line, sizeof line, "S2 seq=%u tx=", seq);
    p = hex(p, tx, sizeof tx);
    p += sprintf(p, " rx=");
    p = hex(p, rx, n);
    if (link != LINK_OK) {
        snprintf(p, sizeof line - (size_t)(p-line), " err=%s\r\n", link_names[link]);
    } else {
        rtu_status status = rtu_parse(&sensor, rx, n, regs, 2, &ex);
        if (status == RTU_OK) {
            int t = regs[0] >= 10000 ? 10000 - (int)regs[0] : (int)regs[0];
            snprintf(p, sizeof line - (size_t)(p-line), " temp_x10=%d rh_x10=%u\r\n",
                     t, (unsigned)regs[1]);
        } else {
            snprintf(p, sizeof line - (size_t)(p-line), " err=%s ex=%02X\r\n",
                     errors[status], (unsigned)ex);
        }
    }
    board_log(line);
}

int main(void)
{
    board_init();
    if (rtu_request(&sensor, tx, sizeof tx) != RTU_OK) {
        board_log("CONFIG ERROR\r\n");
        for (;;) board_feed();
    }
    unsigned seq = 0;
    uint32_t last = board_ms();
    for (;;) {
        if (board_ms() - last >= PERIOD_MS) {
            last = board_ms();
            poll_sensor(++seq);
            board_feed();
        }
    }
}
