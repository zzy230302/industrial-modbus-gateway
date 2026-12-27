#ifndef GATEWAY_BOARD_H
#define GATEWAY_BOARD_H
#include <stdint.h>
#include <stddef.h>
#ifdef GATEWAY_STAGE4
uint32_t board_session_word(void);
#endif
#define SENSOR_BAUD 9600u
#define RESPONSE_MS 200u
#define PERIOD_MS 1000u
enum link_status { LINK_OK, LINK_TX, LINK_UART, LINK_OVERFLOW, LINK_DEADLINE };
void board_init(void);
void board_feed(void);
uint32_t board_ms(void);
void board_log(const char *text);
enum link_status board_exchange(const uint8_t tx[8], uint8_t rx[256], size_t *len);
enum link_status board_exchange_timed(const uint8_t tx[8], uint8_t rx[256],
                                      size_t *len, uint32_t timeout_ms);
#endif
