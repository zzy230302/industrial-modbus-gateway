static int critical;
#define taskENTER_CRITICAL() (++critical)
#define taskEXIT_CRITICAL() (--critical)
#define xTaskGetCurrentTaskHandle() ((void *)&uart)
#define vTaskNotifyGiveFromISR(task, flag) (*(flag)=1)
static unsigned ulTaskNotifyTake(int clear, TickType_t timeout);
