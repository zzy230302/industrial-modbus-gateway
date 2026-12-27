#include "net_support.h"
#include "board.h"

/* ATK's four permanent DMA descriptor/buffer allocations in internal SRAM. */
static uint32_t pool[4096];
static unsigned used;

void *mymalloc(unsigned arena, unsigned length)
{
    unsigned words = (length + 3u) / 4u;
    if (arena != SRAMIN || words > 4096u - used) return NULL;
    used += words;
    return &pool[used - words];
}

void myfree(unsigned arena, void *ptr)
{
    (void)arena;
    (void)ptr;
    used = 0;
}

void delay_ms(uint32_t ms) { HAL_Delay(ms); }

int fputc(int ch, FILE *stream)
{
    (void)stream;
    char buf[2] = {(char)ch, 0};
    board_log(buf);
    return ch;
}
