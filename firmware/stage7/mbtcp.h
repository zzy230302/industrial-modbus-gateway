#ifndef GATEWAY_MBTCP_H
#define GATEWAY_MBTCP_H
#include "poll.h"

enum { TCP_ADU_MAX = 260, TCP_REPLY_MAX = 25, TCP_REGISTERS = 8 };

/* Returns the total ADU length from its 6-byte prefix or zero on invalid MBAP. */
size_t mbtcp_size(const uint8_t prefix[6]);
/* Supply one complete ADU and two immutable snapshots. A zero result requests closure. */
size_t mbtcp_read(const uint8_t *adu, size_t len, const snapshot stations[2],
                  uint32_t now, uint8_t out[TCP_REPLY_MAX]);
#endif
