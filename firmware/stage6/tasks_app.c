#include "board.h"
#include "rtu.h"
#include "stm32f4xx_hal.h"
#include "FreeRTOS.h"
#include "task.h"
#include "queue.h"
#include <stdio.h>

#define DEPTH 8
typedef struct { char text[960]; } message;
static StaticQueue_t control;
static uint8_t storage[DEPTH * sizeof(message)];
static QueueHandle_t reports;
static StaticTask_t tcbs[3];
static StackType_t acq_stack[768], tx_stack[640], wd_stack[256];
static TaskHandle_t acq, tx, wd;
static volatile uint32_t heartbeat, peak, dropped;
extern volatile uint32_t report_errors;
extern void acquisition(void *);
extern void xPortSysTickHandler(void);

void SysTick_Handler(void)
{
    HAL_IncTick();
    if (xTaskGetSchedulerState() != taskSCHEDULER_NOT_STARTED)
        xPortSysTickHandler();
}

void gateway_fault(void)
{
    __disable_irq();
    for (;;) {} /* IWDG restarts after a fault */
}

void vApplicationStackOverflowHook(TaskHandle_t task, char *name)
{
    (void)task;
    (void)name;
    gateway_fault();
}

void acquisition_alive(void) { ++heartbeat; }

/* Only the acquisition task produces messages, and it has higher priority
   than the consumer. The source is the full 960-byte static line array. */
void publish(const char *line)
{
    if (xQueueSend(reports, line, 0) != pdPASS) ++dropped;
    uint32_t depth = uxQueueMessagesWaiting(reports);
    if (depth > peak) peak = depth;
}

static void reporter(void *arg)
{
    (void)arg;
    static message current;
    uint32_t last = board_ms();
    for (;;) {
        if (xQueueReceive(reports, &current, 500) == pdPASS)
            board_log(current.text);
        if (board_ms() - last >= 5000) {
            last = board_ms();
            int n = sprintf(current.text,
                "D6 ms=%u stack_acq=%u stack_tx=%u stack_wd=%u peak=%u drop=%u txerr=%u",
                (unsigned)last, (unsigned)uxTaskGetStackHighWaterMark(acq),
                (unsigned)uxTaskGetStackHighWaterMark(tx),
                (unsigned)uxTaskGetStackHighWaterMark(wd),
                (unsigned)peak, (unsigned)dropped, (unsigned)report_errors);
            unsigned crc = rtu_crc16((uint8_t *)current.text, (size_t)n);
            sprintf(current.text+n, "*%04X\r\n", crc);
            board_log(current.text);
        }
    }
}

static void supervisor(void *arg)
{
    (void)arg;
    uint32_t observed = 0;
    for (;;) {
        vTaskDelay(250);
        uint32_t fresh = heartbeat;
        if (fresh != observed) {
            observed = fresh;
            board_feed();
        }
    }
}

int main(void)
{
    board_init();
    reports = xQueueCreateStatic(DEPTH, sizeof(message), storage, &control);
    acq = xTaskCreateStatic(acquisition, "acquire", 768, NULL, 3, acq_stack, &tcbs[0]);
    tx = xTaskCreateStatic(reporter, "report", 640, NULL, 1, tx_stack, &tcbs[1]);
    wd = xTaskCreateStatic(supervisor, "watchdog", 256, NULL, 4, wd_stack, &tcbs[2]);
    configASSERT(reports && acq && tx && wd);
#ifdef GATEWAY_STAGE7
    extern void net_start(void);
    net_start();
#endif
    vTaskStartScheduler();
    gateway_fault();
    return 1;
}
