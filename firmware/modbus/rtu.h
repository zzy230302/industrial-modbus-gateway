#ifndef GATEWAY_RTU_H
#define GATEWAY_RTU_H
#include <stdint.h>
#include <stddef.h>

typedef struct {
    uint8_t station, function;
    uint16_t start, count;
} rtu_query;

typedef enum {
    RTU_OK, RTU_ARGUMENT, RTU_CAPACITY, RTU_TIMEOUT, RTU_TRUNCATED,
    RTU_LENGTH, RTU_CRC, RTU_STATION, RTU_FUNCTION, RTU_EXCEPTION
} rtu_status;

uint16_t rtu_crc16(const uint8_t *data, size_t len);
/* 成功时恰好写入 8 字节。 */
rtu_status rtu_request(const rtu_query *q, uint8_t *dst, size_t capacity);
/* 输入为已分帧的响应。capacity 按寄存器计。仅成功更新 regs，
   仅 RTU_EXCEPTION 更新可选的 exception。len 为 0 表示接收窗口到期。 */
rtu_status rtu_parse(const rtu_query *q, const uint8_t *frame, size_t len,
                     uint16_t *regs, size_t capacity, uint8_t *exception);
#endif
