# 阶段 7 · 网络硬件自检

当前先验证电脑直连开发板的物理链路和 IPv4 应答。NetCheck 是临时自检固件，运行时暂停 RTU 采集、看门狗和 S4 上报，不提供 TCP 服务。回退时按[阶段 6](stage6.md)重新烧录 GatewayStage6。

## 直连接线

1. 电脑使用有线网口，Wi-Fi 可以保持连接。网线另一端插开发板 ETHERNET 金属 RJ45 口，位于 RS485 蓝色端子旁。无需改动 A、B、P4、DAP 和 USB UART。
2. 关闭上位机、模拟器和串口助手。不要把自检地址配置到 Wi-Fi 网卡。电脑有线网卡保持自动获取 IPv4，直连没有 DHCP 时等待 Windows 自动分配 169.254.x.x/16。板端实验地址设为 169.254.75.30/16，无默认网关，只用于隔离直连。
3. 用 Keil 打开 firmware/stage7/netcheck/MDK/netcheck.uvprojx，确认目标 NetCheck，按 F7 编译，F8 下载。看到 Verify OK 后保持连接。若没有开始运行，记录 Keil 输出和网口指示灯状态。
4. 使用 Get-NetAdapter -Physical 核对有线网卡 ifIndex，确认 USB UART 的 COM 号。当前电脑为 19 和 COM3，换电脑后需核对。运行 `python tools/check_netcheck.py --board COM3 --interface 19`，检查串口 PHY 状态、电脑地址和四次 Ping。记录保存在 logs/netcheck-*.json。只有收到有效 PHY 标识、链路状态和四次目标地址的应答才通过。无应答时先检查串口、网线和地址，不要关闭防火墙或修改默认路由。

## 工程生成

在仓库根目录运行 `python firmware/stage7/prepare.py "F:\视频2\【正点原子】探索者STM32F407开发板V3 资料盘(A盘)"`。需要资料盘中解压好的无屏幕验收工程及标准 HAL 例程 ZIP。生成文件仅留在本机，原始资料不改动。

从无屏幕验收工程 Middlewares/TEST/test.c 中单独提取 net_test 的初始化和 PHY 检查，省去其他外设验收和末尾拉低 PHY 复位的步骤。使用该工程的以太网 BSP 和 lwIP 2.1.3。适配 AC6、内部 SRAM 和静态地址，保留 ARP、ICMP。原工程启用 TCP、UDP 时当前 Keil 链接器报告 L6050U，验证网络硬件时关闭两者。网络自检构建通过，正式固件仍需启用 TCP 并重新检查程序体积。

## 引脚核对

根据资料盘《探索者 V3 硬件参考手册》和无屏幕验收工程，V3 使用 YT8512C 配置，PHY 地址 0，实际标识以串口读回为准。

| 功能 | 引脚 |
|---|---|
| REF_CLK、CRS_DV | PA1、PA7 |
| RXD0、RXD1 | PC4、PC5 |
| TX_EN、TXD0、TXD1 | PG11、PG13、PG14 |
| MDIO、MDC、PHY_RESET | PA2、PC1、PD3 |
| USART2 TX、RX、RS485 方向 | PA2、PA3、PG8 |

PA2 同时接 PHY 管理总线和 USART2 TX。自检阶段 PG8 保持接收，PA2 交给 MDIO。正式集成时必须序列化管理访问和串口发送，并验证拔插网线时采集持续。PD3 的端口时钟由自检入口显式开启。

## 当前验证范围

PC 端可在 VS x64 Native Tools 命令行运行 tests/stage7/run.bat，检查只读协议单元。硬件链路、TCP 接入和 T09 需另行实测。
