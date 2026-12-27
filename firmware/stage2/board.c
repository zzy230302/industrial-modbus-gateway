#include "board.h"
#include "stm32f4xx_hal.h"
#include <string.h>
#if defined(GATEWAY_STAGE4)
#define BOOT_NAME "BOOT stage4"
/* PLLQ supplies 48 MHz. A new pair of words identifies each boot, even
   when USB_UART was disconnected during reset. Never reuse a placeholder. */
uint32_t board_session_word(void)
{
    __HAL_RCC_RNG_CLK_ENABLE();
    RNG->CR |= RNG_CR_RNGEN;
    uint32_t start = board_ms();
    while (board_ms() - start < 100) {
        uint32_t status = RNG->SR;
        if (status & (RNG_SR_CECS | RNG_SR_SECS)) break;
        if (status & RNG_SR_DRDY) return RNG->DR;
    }
    board_log("SESSION ERROR\r\n");
    for (;;) board_feed();
}
#elif defined(GATEWAY_STAGE3)
#define BOOT_NAME "BOOT stage3"
#else
#define BOOT_NAME "BOOT stage2"
#endif

#if HSE_VALUE != 8000000U
#error Check HSE_VALUE for Explorer V3
#endif

static UART_HandleTypeDef console, bus;
static IWDG_HandleTypeDef watchdog;

#ifndef GATEWAY_STAGE6
void SysTick_Handler(void) { HAL_IncTick(); }
#endif
uint32_t board_ms(void) { return HAL_GetTick(); }
void board_feed(void) { HAL_IWDG_Refresh(&watchdog); }

static void require(HAL_StatusTypeDef rc)
{
    if (rc != HAL_OK) {
        for (;;) { /* Halt at initialization error for SWD inspection. */ }
    }
}

static void clock_init(void)
{
    __HAL_RCC_PWR_CLK_ENABLE();
    __HAL_PWR_VOLTAGESCALING_CONFIG(PWR_REGULATOR_VOLTAGE_SCALE1);
    RCC_OscInitTypeDef osc = {0};
    osc.OscillatorType = RCC_OSCILLATORTYPE_HSE | RCC_OSCILLATORTYPE_LSI;
    osc.HSEState = RCC_HSE_ON;
    osc.LSIState = RCC_LSI_ON;
    osc.PLL.PLLState = RCC_PLL_ON;
    osc.PLL.PLLSource = RCC_PLLSOURCE_HSE;
    osc.PLL.PLLM = 8;
    osc.PLL.PLLN = 336;
    osc.PLL.PLLP = RCC_PLLP_DIV2;
    osc.PLL.PLLQ = 7;
    require(HAL_RCC_OscConfig(&osc));
    RCC_ClkInitTypeDef clk = {0};
    clk.ClockType = RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_HCLK |
                    RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_PLLCLK;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV4;
    clk.APB2CLKDivider = RCC_HCLK_DIV2;
    require(HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_5));
}

static void uart_init(UART_HandleTypeDef *h, USART_TypeDef *port, uint32_t baud)
{
    h->Instance = port;
    h->Init.BaudRate = baud;
    h->Init.WordLength = UART_WORDLENGTH_8B;
    h->Init.StopBits = UART_STOPBITS_1;
    h->Init.Parity = UART_PARITY_NONE;
    h->Init.Mode = UART_MODE_TX_RX;
    h->Init.HwFlowCtl = UART_HWCONTROL_NONE;
    h->Init.OverSampling = UART_OVERSAMPLING_16;
    require(HAL_UART_Init(h));
}

#ifdef GATEWAY_STAGE6
volatile uint32_t report_errors;
#endif
void board_log(const char *text)
{
    if (HAL_UART_Transmit(&console, (uint8_t *)text, (uint16_t)strlen(text), 100) != HAL_OK) {
#ifdef GATEWAY_STAGE6
        ++report_errors;
#else
        NVIC_SystemReset();
#endif
    }
}

void board_init(void)
{
    require(HAL_Init());
#ifdef GATEWAY_STAGE6
    /* ATK HAL_Init uses group 2. The CM4F port requires all four
       implemented priority bits to select preemption priority. */
    HAL_NVIC_SetPriorityGrouping(NVIC_PRIORITYGROUP_4);
    if (HAL_NVIC_GetPriorityGrouping() != NVIC_PRIORITYGROUP_4)
        require(HAL_ERROR);
#endif
    clock_init();
    __HAL_RCC_GPIOA_CLK_ENABLE();
    __HAL_RCC_GPIOG_CLK_ENABLE();
    __HAL_RCC_USART1_CLK_ENABLE();
    __HAL_RCC_USART2_CLK_ENABLE();
    GPIO_InitTypeDef pin = {0};
    HAL_GPIO_WritePin(GPIOG, GPIO_PIN_8, GPIO_PIN_RESET);
    pin.Pin = GPIO_PIN_8;
    pin.Mode = GPIO_MODE_OUTPUT_PP;
    pin.Speed = GPIO_SPEED_FREQ_HIGH;
    HAL_GPIO_Init(GPIOG, &pin);
    pin.Mode = GPIO_MODE_AF_PP;
    pin.Pull = GPIO_PULLUP;
    pin.Alternate = GPIO_AF7_USART1;
    pin.Pin = GPIO_PIN_9 | GPIO_PIN_10;
    HAL_GPIO_Init(GPIOA, &pin);
#ifdef GATEWAY_STAGE7
    extern void net_boot(void);
    uart_init(&console, USART1, 115200);
    net_boot();
#endif
    pin.Alternate = GPIO_AF7_USART2;
    pin.Pin = GPIO_PIN_2 | GPIO_PIN_3;
    HAL_GPIO_Init(GPIOA, &pin);
#ifndef GATEWAY_STAGE7
    uart_init(&console, USART1, 115200);
#endif
    uart_init(&bus, USART2, SENSOR_BAUD);
    CoreDebug->DEMCR |= CoreDebug_DEMCR_TRCENA_Msk;
    DWT->CYCCNT = 0;
    DWT->CTRL |= DWT_CTRL_CYCCNTENA_Msk;
#ifdef GATEWAY_NETCHECK
    board_log("NETCHECK ATK V3\r\n");
#else
    watchdog.Instance = IWDG;
    watchdog.Init.Prescaler = IWDG_PRESCALER_64;
    watchdog.Init.Reload = 1999;
    require(HAL_IWDG_Init(&watchdog));
    board_log(__HAL_RCC_GET_FLAG(RCC_FLAG_IWDGRST) ?
              BOOT_NAME " IWDG\r\n" : BOOT_NAME "\r\n");
    __HAL_RCC_CLEAR_RESET_FLAGS();
#endif
}

enum link_status board_exchange(const uint8_t tx[8], uint8_t rx[256], size_t *len)
{
    return board_exchange_timed(tx, rx, len, RESPONSE_MS);
}

enum link_status board_exchange_timed(const uint8_t tx[8], uint8_t rx[256],
                                      size_t *len, uint32_t timeout_ms)
{
    *len = 0;
    /* Reading SR then DR clears stale RXNE and error flags while still in RX. */
    (void)USART2->SR;
    (void)USART2->DR;
    HAL_GPIO_WritePin(GPIOG, GPIO_PIN_8, GPIO_PIN_SET);
    HAL_StatusTypeDef sent = HAL_UART_Transmit(&bus, (uint8_t *)tx, 8, 30);
    /* Blocking HAL waits for TC. Verify it before dropping DE, even on failure
       always release the bus. */
    uint32_t tc = USART2->SR & USART_SR_TC;
    HAL_GPIO_WritePin(GPIOG, GPIO_PIN_8, GPIO_PIN_RESET);
    if (sent != HAL_OK || !tc) return LINK_TX;

#ifdef GATEWAY_STAGE6
    extern enum link_status irq_receive(uint8_t *, size_t *, uint32_t);
    return irq_receive(rx, len, timeout_ms);
#else
    /* 8N1: 3.5 characters = 35 bits. Use cycle ticks to avoid 1 ms rounding. */
    const uint32_t gap = SENSOR_BAUD > 19200u ? (SystemCoreClock / 1000000u) * 1750u :
                         ((SystemCoreClock + SENSOR_BAUD - 1u) / SENSOR_BAUD) * 35u;
    uint32_t start = board_ms(), last = DWT->CYCCNT;
    while (board_ms() - start < timeout_ms) {
        uint32_t sr = USART2->SR;
        if (sr & (USART_SR_ORE | USART_SR_NE | USART_SR_FE | USART_SR_PE)) {
            (void)USART2->DR;
            return LINK_UART;
        }
        if (sr & USART_SR_RXNE) {
            uint8_t byte = (uint8_t)USART2->DR;
            if (*len >= 256) return LINK_OVERFLOW;
            rx[(*len)++] = byte;
            last = DWT->CYCCNT;
        } else if (*len && DWT->CYCCNT - last >= gap) {
            return LINK_OK;
        }
    }
    return *len ? LINK_DEADLINE : LINK_OK; /* rtu_parse classifies zero bytes */
#endif
}
