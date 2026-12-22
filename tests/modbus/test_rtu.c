#include "rtu.h"
#include <stdio.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); return 1; } ++checks; } while (0)

static void seal(uint8_t *buf, size_t n)
{
    uint16_t crc = rtu_crc16(buf, n-2);
    buf[n-2] = (uint8_t)crc;
    buf[n-1] = (uint8_t)(crc >> 8);
}

int main(void)
{
    unsigned checks = 0;
    rtu_query q = {1,4,0,1};
    uint8_t tx[8], ex = 0;
    uint16_t regs[125] = {0};
    /* 中盛手册 2.4 的单寄存器示例 */
    const uint8_t request[] = {1,4,0,0,0,1,0x31,0xca};
    uint8_t rx[256] = {1,4,2,3,0xe8,0xb9,0x8e};
    CHECK(rtu_crc16((const uint8_t *)"123456789",9) == 0x4b37);
    CHECK(rtu_request(&q,tx,8) == RTU_OK && !memcmp(tx,request,8));
    CHECK(rtu_request(&q,tx,7) == RTU_CAPACITY);
    CHECK(rtu_request(NULL,tx,8) == RTU_ARGUMENT);
    CHECK(rtu_parse(&q,rx,7,regs,1,NULL) == RTU_OK && regs[0] == 1000);
    CHECK(rtu_parse(&q,NULL,0,regs,1,NULL) == RTU_TIMEOUT);
    CHECK(rtu_parse(&q,NULL,7,regs,1,NULL) == RTU_ARGUMENT);
    for (size_t n=1; n<7; ++n)
        CHECK(rtu_parse(&q,rx,n,regs,1,NULL) == RTU_TRUNCATED);
    CHECK(rtu_parse(&q,rx,8,regs,1,NULL) == RTU_LENGTH);
    CHECK(rtu_parse(&q,rx,7,regs,0,NULL) == RTU_CAPACITY);
    rx[4] ^= 1;
    CHECK(rtu_parse(&q,rx,7,regs,1,NULL) == RTU_CRC);
    rx[4] ^= 1;
    q.station=2;
    CHECK(rtu_parse(&q,rx,7,regs,1,NULL) == RTU_STATION);
    q.station=1; q.function=3;
    CHECK(rtu_parse(&q,rx,7,regs,1,NULL) == RTU_FUNCTION);
    q.function=4; q.count=2;
    CHECK(rtu_parse(&q,rx,7,regs,2,NULL) == RTU_LENGTH);
    rx[1]=0x84; rx[2]=2; seal(rx,5);
    CHECK(rtu_parse(&q,rx,5,regs,2,&ex) == RTU_EXCEPTION && ex==2);
    CHECK(regs[0]==1000);
    /* 与 Python 测试共享合成的双寄存器样本。 */
    const uint8_t dual[] = {1,4,4,0x28,0x0a,1,0xf4,0xd2,0x31};
    CHECK(rtu_request(&q,tx,8)==RTU_OK && tx[6]==0x71 && tx[7]==0xcb);
    CHECK(rtu_parse(&q,dual,sizeof dual,regs,2,NULL)==RTU_OK &&
          regs[0]==10250 && regs[1]==500);
    q=(rtu_query){247,3,0xff83,125};
    CHECK(rtu_request(&q,tx,8)==RTU_OK && tx[2]==255 && tx[3]==131 && tx[5]==125);
    rx[0]=247; rx[1]=3; rx[2]=250; rx[251]=0xab; rx[252]=0xcd; seal(rx,255);
    CHECK(rtu_parse(&q,rx,255,regs,125,NULL)==RTU_OK && regs[124]==0xabcd);
    q.start++;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    q.start=0; q.count=126;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    q.count=0;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    q.count=1; q.station=0;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    q.station=248;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    q.station=1; q.function=6;
    CHECK(rtu_request(&q,tx,8)==RTU_ARGUMENT);
    printf("PASS: %u C checks\n", checks);
    return 0;
}
