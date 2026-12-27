#include "poll.h"
#include <string.h>

const char *poll_name(poll_result result)
{
    static const char *const names[POLL_CODES] = {
        "OK", "TIMEOUT", "CRC", "TRUNCATED", "EXCEPTION",
        "FRAME", "TX", "UART", "OVERFLOW", "DEADLINE"
    };
    return names[result];
}

int poll_init(device *list, const device_config *configs, size_t count, uint32_t now)
{
    if (!list || !configs || !count) return 0;
    for (size_t i = 0; i < count; ++i) {
        device *d = &list[i];
        const device_config *c = &configs[i];
        memset(d, 0, sizeof *d);
        if (!c->period_ms || c->period_ms > INT32_MAX || !c->timeout_ms ||
            c->timeout_ms >= c->period_ms || !c->offline_after ||
            c->query.count != 2 || rtu_request(&c->query, d->tx, 8) != RTU_OK)
            return 0;
        for (size_t j = 0; j < i; ++j)
            if (configs[j].query.station == c->query.station) return 0;
        d->config = c;
        /* Spread equal-period devices across the bus. */
        d->due = now + (uint32_t)(((uint64_t)i * c->period_ms) / count);
    }
    return 1;
}

/* One outstanding transaction on this half-duplex bus. A retry yields to
   other due devices. Unsigned subtraction also handles the 32-bit tick wrap. */
device *poll_next(device *list, size_t count, size_t *cursor, uint32_t now)
{
    for (size_t n = 0; n < count; ++n) {
        size_t i = (*cursor + n) % count;
        device *d = &list[i];
        if (!d->retry_pending && now - d->due > INT32_MAX) continue;
        if (d->retry_pending) {
            ++d->attempt;
            ++d->data.retries;
            d->retry_pending = 0;
        } else {
            d->started = now;
            d->attempt = 1;
        }
        *cursor = (i + 1) % count;
        return d;
    }
    return NULL;
}

static poll_result parse(device *d, const uint8_t *rx, size_t len)
{
    uint16_t regs[2];
    switch (rtu_parse(&d->config->query, rx, len, regs, 2, &d->exception)) {
    case RTU_OK:
        d->data.temp_x10 = regs[0] >= 10000 ? 10000 - (int32_t)regs[0] : regs[0];
        d->data.rh_x10 = regs[1];
        return POLL_OK;
    case RTU_TIMEOUT: return POLL_TIMEOUT;
    case RTU_TRUNCATED: return POLL_SHORT;
    case RTU_CRC: return POLL_CRC;
    case RTU_EXCEPTION: return POLL_EXCEPTION;
    default: return POLL_FRAME;
    }
}

void poll_complete(device *d, uint32_t now, poll_result link,
                   const uint8_t *rx, size_t len)
{
    snapshot *s = &d->data;
    const device_config *c = d->config;
    d->exception = 0;
    d->result = link == POLL_OK ? parse(d, rx, len) : link;
    if (d->result == POLL_OK) {
        s->valid = 1;
        s->last_ok_ms = now;
        s->failures = 0;
        s->state = HEALTHY;
        ++s->successes;
    } else {
        ++s->errors[d->result];
        if (d->attempt <= c->retries) {
            d->retry_pending = 1;
            return;
        }
        if (s->failures < UINT32_MAX) ++s->failures;
        s->state = s->failures >= c->offline_after ? OFFLINE : DEGRADED;
    }
    ++s->rounds;
    s->last_ms = now - d->started;
    s->total_ms += s->last_ms;
    if (s->last_ms > s->max_ms) s->max_ms = s->last_ms;
    /* Skip missed slots instead of replaying a burst after a stall. */
    d->due += (1u + (now - d->due) / c->period_ms) * c->period_ms;
}
