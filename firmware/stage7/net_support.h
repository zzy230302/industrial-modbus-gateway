#ifndef NET_SUPPORT_H
#define NET_SUPPORT_H
#include "stm32f4xx_hal.h"
#include <stdio.h>
#define SRAMIN 0
#define LED1_TOGGLE() ((void)0)
void delay_ms(uint32_t ms);
void *mymalloc(unsigned arena, unsigned length);
void myfree(unsigned arena, void *ptr);
#endif
