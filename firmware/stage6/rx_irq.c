#include "board.h"
#include "stm32f4xx_hal.h"
#include "FreeRTOS.h"
#include "task.h"

#define ERR (USART_SR_ORE | USART_SR_FE | USART_SR_NE | USART_SR_PE)
static TaskHandle_t owner;
static uint8_t *buffer;
static volatile size_t used;
static volatile uint32_t last;
static volatile enum link_status result;
static uint32_t gap;

void USART2_IRQHandler(void)
{
    uint32_t sr = USART2->SR;
    if (!(sr & (ERR | USART_SR_IDLE | USART_SR_RXNE))) return;
    uint8_t value = (uint8_t)USART2->DR; /* SR then DR clears IDLE and errors */
    if (!owner) return;
    uint32_t now = DWT->CYCCNT;
    if (sr & ERR) result = LINK_UART;
    else if (sr & USART_SR_RXNE) {
        if (used && now - last >= gap) return; /* already framed */
        if (used >= 256) result = LINK_OVERFLOW;
        else {
            buffer[used++] = value;
            last = now;
        }
    }
    if (result != LINK_OK || (sr & USART_SR_IDLE)) {
        BaseType_t wake = pdFALSE;
        vTaskNotifyGiveFromISR(owner, &wake);
        portYIELD_FROM_ISR(wake);
    }
}

enum link_status irq_receive(uint8_t *rx, size_t *len, uint32_t timeout)
{
    (void)ulTaskNotifyTake(pdTRUE, 0);
    uint32_t start = board_ms();
    gap = SENSOR_BAUD > 19200u ? (SystemCoreClock / 1000000u) * 1750u :
          ((SystemCoreClock + SENSOR_BAUD - 1u) / SENSOR_BAUD) * 35u;
    buffer = rx;
    used = 0;
    result = LINK_OK;
    owner = xTaskGetCurrentTaskHandle();
    HAL_NVIC_SetPriority(USART2_IRQn, 6, 0);
    HAL_NVIC_EnableIRQ(USART2_IRQn);
    USART2->CR1 |= USART_CR1_RXNEIE | USART_CR1_IDLEIE;
    for (;;) {
        taskENTER_CRITICAL();
        uint32_t elapsed = board_ms() - start;
        if (result != LINK_OK || (used && DWT->CYCCNT - last >= gap) || elapsed >= timeout) {
            USART2->CR1 &= ~(USART_CR1_RXNEIE | USART_CR1_IDLEIE);
            HAL_NVIC_DisableIRQ(USART2_IRQn);
            NVIC_ClearPendingIRQ(USART2_IRQn);
            owner = NULL;
            *len = used;
            if (result == LINK_OK && used && DWT->CYCCNT - last < gap)
                result = LINK_DEADLINE;
            taskEXIT_CRITICAL();
            return result;
        }
        /* IDLE indicates one character only. Recheck the DWT timestamp
           after each tick until the full RTU silence has elapsed. */
        TickType_t wait = used ? 1 : timeout - elapsed;
        taskEXIT_CRITICAL();
        (void)ulTaskNotifyTake(pdTRUE, wait);
    }
}
