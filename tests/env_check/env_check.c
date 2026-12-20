/*
 * env_check.c —— 阶段 0：验证电脑上的 C 编译环境
 *
 * 用途：后续固件的 Modbus 协议层是纯 C、不依赖 HAL，会在电脑上编译并跑单元测试。
 * 这个程序先确认三件事：
 *   1. 编译器能用，且支持 C99 的 <stdint.h>（协议层全部用定长整数）；
 *   2. 定长整数的大小符合预期；
 *   3. 打印本机字节序。Modbus 在线路上是大端（高字节在前），而 STM32 和 x86 都是小端，
 *      所以协议层必须逐字节拼装，不能直接把内存里的 uint16_t 拷进帧里。
 *
 * 全部检查通过时返回 0，否则返回 1，方便以后放进自动化脚本。
 */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

static const char *compiler_name(void)
{
#if defined(_MSC_VER)
    return "MSVC";
#elif defined(__clang__)
    return "Clang";
#elif defined(__GNUC__)
    return "GCC";
#else
    return "unknown";
#endif
}

static int is_little_endian(void)
{
    const uint16_t probe = 0x0102u;
    const uint8_t *first = (const uint8_t *)&probe;
    return *first == 0x02u;
}

int main(void)
{
    int failures = 0;

    printf("compiler      : %s\n", compiler_name());
    printf("sizeof(uint8_t)  = %u\n", (unsigned)sizeof(uint8_t));
    printf("sizeof(uint16_t) = %u\n", (unsigned)sizeof(uint16_t));
    printf("sizeof(uint32_t) = %u\n", (unsigned)sizeof(uint32_t));
    printf("byte order    : %s\n", is_little_endian() ? "little-endian" : "big-endian");

    /* 用表格比较而不是 if (sizeof(x) != n)：后者是常量条件，MSVC /W4 会报 C4127 警告 */
    {
        static const struct { const char *name; size_t actual; size_t expected; } sizes[] = {
            { "uint8_t",  sizeof(uint8_t),  1u },
            { "uint16_t", sizeof(uint16_t), 2u },
            { "uint32_t", sizeof(uint32_t), 4u },
        };
        size_t i;
        for (i = 0; i < sizeof(sizes) / sizeof(sizes[0]); i++) {
            if (sizes[i].actual != sizes[i].expected) {
                printf("FAIL: %s is %u bytes, expected %u\n", sizes[i].name,
                       (unsigned)sizes[i].actual, (unsigned)sizes[i].expected);
                failures++;
            }
        }
    }

    /* 演示 Modbus 线路上的大端拼装：寄存器值 0x0102 发送顺序应为 01 02 */
    {
        const uint16_t reg = 0x0102u;
        const uint8_t wire[2] = { (uint8_t)(reg >> 8), (uint8_t)(reg & 0xFFu) };
        printf("register 0x%04X on the wire: %02X %02X\n", (unsigned)reg, wire[0], wire[1]);
        if (wire[0] != 0x01u || wire[1] != 0x02u) {
            printf("FAIL: big-endian packing\n");
            failures++;
        }
    }

    printf("%s\n", failures == 0 ? "ENV CHECK PASSED" : "ENV CHECK FAILED");
    return failures == 0 ? 0 : 1;
}
