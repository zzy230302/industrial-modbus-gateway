#include <stdint.h>
#include <stddef.h>

extern uint32_t _sidata, _sdata, _edata, _sbss, _ebss;
extern void SystemInit(void);
extern int main(void);

void Reset_Handler(void)
{
    SystemInit();
    uint32_t *src = &_sidata;
    for (uint32_t *p = &_sdata; p < &_edata; ++p) *p = *src++;
    for (uint32_t *p = &_sbss; p < &_ebss; ++p) *p = 0;
    main();
    for (;;) {}
}

/* Bound newlib's heap. All RTOS tasks and ETH DMA buffers are statically sized. */
void *_sbrk(ptrdiff_t step)
{
    static ptrdiff_t used;
    if (step < -used || step > 4096 - used) return (void *)-1;
    void *base = (uint8_t *)&_ebss + used;
    used += step;
    return base;
}
