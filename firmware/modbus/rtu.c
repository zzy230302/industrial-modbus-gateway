#include "rtu.h"

static int valid(const rtu_query *q)
{
    return q && q->station >= 1 && q->station <= 247 &&
           (q->function == 3 || q->function == 4) &&
           q->count >= 1 && q->count <= 125 &&
           (uint32_t)q->start + q->count <= 65536u;
}

uint16_t rtu_crc16(const uint8_t *data, size_t len)
{
    uint16_t crc = 0xffff;
    for (size_t i = 0; i < len; ++i) {
        crc ^= data[i];
        for (unsigned bit = 0; bit < 8; ++bit)
            crc = (uint16_t)((crc >> 1) ^ ((crc & 1u) ? 0xa001u : 0u));
    }
    return crc;
}

rtu_status rtu_request(const rtu_query *q, uint8_t *dst, size_t capacity)
{
    if (!valid(q) || !dst) return RTU_ARGUMENT;
    if (capacity < 8) return RTU_CAPACITY;
    dst[0] = q->station;
    dst[1] = q->function;
    dst[2] = (uint8_t)(q->start >> 8);
    dst[3] = (uint8_t)q->start;
    dst[4] = (uint8_t)(q->count >> 8);
    dst[5] = (uint8_t)q->count;
    uint16_t crc = rtu_crc16(dst, 6);
    dst[6] = (uint8_t)crc;
    dst[7] = (uint8_t)(crc >> 8);
    return RTU_OK;
}

rtu_status rtu_parse(const rtu_query *q, const uint8_t *frame, size_t len,
                     uint16_t *regs, size_t capacity, uint8_t *exception)
{
    if (!valid(q) || !regs || (!frame && len)) return RTU_ARGUMENT;
    if (!len) return RTU_TIMEOUT;
    if (len < 5) return RTU_TRUNCATED;
    int fault = (frame[1] & 0x80) != 0;
    size_t expected = fault ? 5u : 5u + frame[2];
    if (expected > 256 || len > expected) return RTU_LENGTH;
    if (len < expected) return RTU_TRUNCATED;
    if (rtu_crc16(frame, len) != 0) return RTU_CRC;
    if (frame[0] != q->station) return RTU_STATION;
    if ((frame[1] & 0x7f) != q->function) return RTU_FUNCTION;
    if (fault) {
        if (exception) *exception = frame[2];
        return RTU_EXCEPTION;
    }
    if (frame[2] != 2u * q->count) return RTU_LENGTH;
    if (capacity < q->count) return RTU_CAPACITY;
    for (size_t i = 0; i < q->count; ++i)
        regs[i] = (uint16_t)(((uint16_t)frame[3 + 2*i] << 8) | frame[4 + 2*i]);
    return RTU_OK;
}
