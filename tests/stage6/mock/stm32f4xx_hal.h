/* Host-only USART register model. */
#include <assert.h>
#define USART_SR_ORE 8u
#define USART_SR_NE 4u
#define USART_SR_FE 2u
#define USART_SR_PE 1u
#define USART_SR_IDLE 16u
#define USART_SR_RXNE 32u
#define USART_CR1_IDLEIE 16u
#define USART_CR1_RXNEIE 32u
#define USART2_IRQn 38
#define SystemCoreClock 168000000u
static struct { uint32_t SR, DR, CR1; } uart;
static struct { uint32_t CYCCNT; } clock_reg;
#define USART2 (&uart)
#define DWT (&clock_reg)
static int enabled;
#define HAL_NVIC_SetPriority(irq, p, sub) assert((irq)==38 && (p)==6 && !(sub))
#define HAL_NVIC_EnableIRQ(irq) (enabled=1)
#define HAL_NVIC_DisableIRQ(irq) (enabled=0)
#define NVIC_ClearPendingIRQ(irq) assert(!enabled)
