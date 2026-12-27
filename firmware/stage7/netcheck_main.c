#include "board.h"
#include "net_support.h"
#include "lwip_comm.h"
extern void net_test(void);

int main(void)
{
    board_init();
    __HAL_RCC_GPIOD_CLK_ENABLE(); /* PD3 is PHY reset on V3. */
    net_test();
    uint32_t last = board_ms() - 2000;
    for (;;) {
        if (board_ms() - last >= 2000) {
            last = board_ms();
            printf("NETCHECK ip=169.254.75.30 phy=%04X:%04X bsr=%04X sr=%04X\r\n",
                (unsigned)ethernet_read_phy(2), (unsigned)ethernet_read_phy(3),
                (unsigned)ethernet_read_phy(PHY_BSR), (unsigned)ethernet_read_phy(PHY_SR));
        }
        lwip_periodic_handle();
    }
}
