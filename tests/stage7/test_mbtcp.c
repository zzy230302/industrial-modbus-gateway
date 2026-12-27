#include "mbtcp.h"
#include <assert.h>
#include <string.h>
#include <stdio.h>

int main(void)
{
    snapshot s[2] = {0};
    s[0].temp_x10 = -25;
    s[0].rh_x10 = 455;
    s[0].state = OFFLINE;
    s[0].valid = 1;
    s[0].last_ok_ms = UINT32_MAX - 999u;
    uint8_t q[] = {0xab,0xcd,0,0,0,6,1,3,0,0,0,8};
    uint8_t out[TCP_REPLY_MAX];
    const uint8_t expected[] = {0xab,0xcd,0,0,0,19,1,3,16,255,231,1,199,0,3,0,2,0,0,0,0,0,0,255,255};
    assert(mbtcp_size(q) == 12);
    for (size_t i=0; i<12; ++i) assert(!mbtcp_read(q,i,s,1000,out));
    assert(mbtcp_read(q,12,s,1000,out) == sizeof expected);
    assert(memcmp(out,expected,sizeof expected)==0);
    q[7]=4; q[9]=3; q[11]=1;
    assert(mbtcp_read(q,12,s,70000000,out)==11 && out[7]==4 && out[9]==255 && out[10]==255);
    q[9]=7; q[11]=2;
    assert(mbtcp_read(q,12,s,1,out)==9 && out[7]==0x84 && out[8]==2);
    q[8]=q[9]=255;
    assert(mbtcp_read(q,12,s,1,out)==9 && out[8]==2);
    q[11]=0;
    assert(mbtcp_read(q,12,s,1,out)==9 && out[8]==3);
    q[11]=126;
    assert(mbtcp_read(q,12,s,1,out)==9 && out[8]==3);
    q[7]=6;
    assert(mbtcp_read(q,12,s,1,out)==9 && out[7]==0x86 && out[8]==1);
    q[7]=3; q[5]=2;
    assert(mbtcp_read(q,8,s,1,out)==9 && out[8]==3);
    q[5]=1;
    assert(!mbtcp_size(q));
    q[5]=255;
    assert(!mbtcp_size(q));
    q[5]=6; q[3]=1;
    assert(!mbtcp_size(q));
    puts("PASS: Modbus TCP read-only protocol (host)");
    return 0;
}
