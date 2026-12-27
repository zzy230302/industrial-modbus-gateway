/* PC harness for the actual scheduler and stage 3 logging. No physical ports. */
#include <stdio.h>
#include <stdlib.h>
#include <assert.h>
#include <string.h>
#define main embedded_main
#include "../../firmware/stage3/main.c"
#undef main

static uint32_t clock_ms;
void board_init(void) {}
void board_feed(void) {}
uint32_t board_ms(void) { return clock_ms; }
void board_log(const char *data)
{
    fwrite(data, 1, strlen(data)-2, stdout);
    puts("");
    fflush(stdout);
    clock_ms += 18;
}

enum link_status board_exchange_timed(const uint8_t tx[8], uint8_t frame[256],
                                      size_t *len, uint32_t timeout)
{
    char input[520];
    printf("TX ");
    for (size_t i = 0; i < 8; ++i) printf("%02X", (unsigned)tx[i]);
    puts("");
    fflush(stdout);
    if (!fgets(input, sizeof input, stdin)) exit(0);
    *len = 0;
    for (size_t i = 0; input[i] && input[i] != '\n'; i += 2) {
        char pair[3] = {input[i], input[i+1], 0};
        assert(*len < 256);
        frame[(*len)++] = (uint8_t)strtoul(pair, NULL, 16);
    }
    clock_ms += *len ? 30 : timeout + 9;
    return LINK_OK;
}

static void checks(void)
{
    device_config cfg[] = {{{1,3,0,2}, 1000, 200, 1, 3}, {{2,4,0,2}, 1000, 200, 0, 1}};
    device list[2];
    size_t cursor = 0;
    assert(poll_init(list,cfg,2,0));
    assert(!list[0].data.valid && list[0].data.state == UNKNOWN);
    assert(poll_next(list,2,&cursor,0) == list);
    poll_complete(list,200,POLL_UART,NULL,0);
    assert(list[0].retry_pending && !list[0].data.failures);
    assert(poll_next(list,2,&cursor,501) == list+1);
    poll_complete(list+1,510,POLL_TX,NULL,0);
    assert(list[1].data.state == OFFLINE && !list[1].data.valid);
    assert(poll_next(list,2,&cursor,520) == list);
    poll_complete(list,540,POLL_OVERFLOW,NULL,0);
    assert(list[0].data.state == DEGRADED && list[0].data.retries == 1);
    assert(list[0].data.total_ms == 540 && list[0].data.max_ms == 540);
    assert(list[0].data.errors[POLL_UART] == 1);
    assert(poll_next(list,2,&cursor,999) == NULL);
    assert(poll_next(list,2,&cursor,4500) == list+1);
    poll_complete(list+1,4510,POLL_DEADLINE,NULL,0);
    assert(list[1].due == 5500);
    cfg[1].query.station = 1;
    assert(!poll_init(list,cfg,2,0));
    cfg[1].query.station = 2;
    cfg[0].query.function = 6;
    assert(!poll_init(list,cfg,2,0));
}

int main(void)
{
    checks();
    clock_ms = UINT32_MAX - 3800;
    size_t cursor = 0;
    assert(poll_init(devices,stations,COUNT,clock_ms));
    for (unsigned seq = 1; ; ++seq) {
        device *d;
        while ((d = poll_next(devices,COUNT,&cursor,clock_ms)) == NULL) ++clock_ms;
        run(d,seq);
    }
}
