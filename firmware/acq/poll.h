#ifndef GATEWAY_POLL_H
#define GATEWAY_POLL_H
#include "rtu.h"

typedef struct {
    rtu_query query;
    uint32_t period_ms, timeout_ms;
    uint8_t retries, offline_after;
} device_config;

typedef enum { UNKNOWN, HEALTHY, DEGRADED, OFFLINE } device_state;
typedef enum {
    POLL_OK, POLL_TIMEOUT, POLL_CRC, POLL_SHORT, POLL_EXCEPTION,
    POLL_FRAME, POLL_TX, POLL_UART, POLL_OVERFLOW, POLL_DEADLINE, POLL_CODES
} poll_result;

typedef struct {
    int32_t temp_x10;
    uint16_t rh_x10;
    uint8_t valid;
    device_state state;
    uint32_t last_ok_ms, failures, errors[POLL_CODES];
    uint32_t rounds, successes, retries, last_ms, max_ms;
    uint64_t total_ms;
} snapshot;

typedef struct {
    const device_config *config;
    snapshot data;
    uint8_t tx[8], exception;
    uint16_t attempt;
    uint32_t due, started;
    poll_result result;
    int retry_pending;
} device;

int poll_init(device *list, const device_config *configs, size_t count, uint32_t now);
device *poll_next(device *list, size_t count, size_t *cursor, uint32_t now);
void poll_complete(device *d, uint32_t now, poll_result link,
                   const uint8_t *rx, size_t len);
const char *poll_name(poll_result result);
#endif
