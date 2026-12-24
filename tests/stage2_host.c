/* Feed captured wire bytes into the same poll and logging code used by the MCU. */
#include <stdio.h>
#include <stdlib.h>
#include <io.h>
#include <fcntl.h>
#define main firmware_main
#include "../firmware/stage2/main.c"
#undef main

void board_init(void) {}
void board_feed(void) {}
uint32_t board_ms(void) { return 0; }
void board_log(const char *s) { fputs(s, stdout); }

static const char *input;

enum link_status board_exchange(const uint8_t request[8], uint8_t response[256], size_t *len)
{
    (void)request;
    *len = 0;
    while (input[0] && input[1] && *len < 256) {
        char byte[] = {input[0], input[1], 0};
        response[(*len)++] = (uint8_t)strtoul(byte, NULL, 16);
        input += 2;
    }
    return LINK_OK;
}

int main(int argc, char **argv)
{
    _setmode(_fileno(stdout), _O_BINARY);
    if (rtu_request(&sensor, tx, sizeof tx) != RTU_OK) return 1;
    for (int i = 1; i < argc; ++i) {
        input = argv[i];
        poll_sensor((unsigned)i);
    }
    return 0;
}
