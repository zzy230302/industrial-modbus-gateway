#include "mbtcp.h"
#include <string.h>

static uint16_t be16(const uint8_t *p)
{
    return (uint16_t)((p[0] << 8) | p[1]);
}

size_t mbtcp_size(const uint8_t prefix[6])
{
    uint16_t n = be16(prefix + 4);
    return be16(prefix + 2) == 0 && n >= 2 && n <= TCP_ADU_MAX - 6 ? 6u + n : 0u;
}

static uint16_t value(const snapshot *s, unsigned slot, uint32_t now)
{
    switch (slot) {
    case 0: return s->valid ? (uint16_t)s->temp_x10 : 0;
    case 1: return s->valid ? s->rh_x10 : 0;
    case 2: return (uint16_t)s->state;
    default: {
        uint32_t age = (now - s->last_ok_ms) / 1000u;
        return !s->valid || age >= UINT16_MAX ? UINT16_MAX : (uint16_t)age;
    }
    }
}

size_t mbtcp_read(const uint8_t *adu, size_t len, const snapshot stations[2],
                  uint32_t now, uint8_t out[TCP_REPLY_MAX])
{
    if (len < 8 || len != mbtcp_size(adu)) return 0;
    memcpy(out, adu, 8);
    out[4] = 0;
    unsigned start = 0, count = 0;
    uint8_t error = 0;
    if (adu[7] != 3 && adu[7] != 4) error = 1;
    else if (len != 12) error = 3;
    else {
        start = be16(adu + 8);
        count = be16(adu + 10);
        if (count == 0 || count > 125) error = 3;
        else if (start >= TCP_REGISTERS || count > TCP_REGISTERS - start) error = 2;
    }
    if (error) {
        out[5] = 3;
        out[7] |= 0x80;
        out[8] = error;
        return 9;
    }
    out[5] = (uint8_t)(3 + 2 * count);
    out[8] = (uint8_t)(2 * count);
    for (unsigned i = 0; i < count; ++i) {
        unsigned address = start + i;
        uint16_t v = value(&stations[address / 4], address % 4, now);
        out[9 + i * 2] = (uint8_t)(v >> 8);
        out[10 + i * 2] = (uint8_t)v;
    }
    return 9 + 2 * count;
}
