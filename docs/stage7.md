# 阶段 7 · 以太网与只读 Modbus TCP

首次上板先验证电脑直连开发板的物理链路和 IPv4 应答。NetCheck 是临时自检固件，运行时暂停 RTU 采集、看门狗和 S4 上报，不提供 TCP 服务。回退时按[阶段 6](stage6.md)重新烧录 GatewayStage6。

## 直连接线

1. 电脑使用有线网口，Wi-Fi 可以保持连接。网线另一端插开发板 ETHERNET 金属 RJ45 口，位于 RS485 蓝色端子旁。无需改动 A、B、P4、DAP 和 USB UART。
2. 关闭上位机、模拟器和串口助手。不要把自检地址配置到 Wi-Fi 网卡。电脑有线网卡保持自动获取 IPv4，直连没有 DHCP 时等待 Windows 自动分配 169.254.x.x/16。板端实验地址设为 169.254.75.30/16，无默认网关，只用于隔离直连。
3. 用 Keil 打开 firmware/stage7/netcheck/MDK/netcheck.uvprojx，确认目标 NetCheck，按 F7 编译，F8 下载。看到 Verify OK 后保持连接。若没有开始运行，记录 Keil 输出和网口指示灯状态。
4. 使用 Get-NetAdapter -Physical 核对有线网卡 ifIndex，确认 USB UART 的 COM 号。当前电脑为 19 和 COM5，换电脑后需核对。运行 `python tools/check_netcheck.py --board COM5 --interface 19`，检查串口 PHY 状态、电脑地址和四次 Ping。记录保存在 logs/netcheck-*.json。只有收到有效 PHY 标识、链路状态和四次目标地址的应答才通过。无应答时先检查串口、网线和地址，不要关闭防火墙或修改默认路由。

## 工程生成

在仓库根目录运行 `python firmware/stage7/prepare.py "F:\视频2\【正点原子】探索者STM32F407开发板V3 资料盘(A盘)"`。需要资料盘中解压好的无屏幕验收工程及标准 HAL 例程 ZIP。生成文件仅留在本机，原始资料不改动。

从无屏幕验收工程 Middlewares/TEST/test.c 中单独提取 net_test 的初始化和 PHY 检查，省去其他外设验收和末尾拉低 PHY 复位的步骤。使用该工程的以太网 BSP 和 lwIP 2.1.3。适配 AC6、内部 SRAM 和静态地址，保留 ARP、ICMP。原工程启用 TCP、UDP 时当前 Keil 链接器报告 L6050U，验证网络硬件时关闭两者。网络自检构建通过，正式固件改用 ARM GCC 并启用 TCP。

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

## 已验证的自检结果

[板端日志与 Ping](../tests/evidence/stage7/netcheck.json)记录了 PHY 读取值 0000:0128、BSR 796D、SR 7F80。电脑网卡 Killer E2600 协商为 100 Mbps。指定有线源地址 169.254.75.133 后收到 4/4 个 Ping 回复。板载串口本轮分配为 COM5，模拟站为 COM6。每次重新连接后用 python -m serial.tools.list_ports -v 核对。

## 正式固件构建

完整工程在当前 Keil 下报告 L6050U，链接镜像 61174 字节。使用本机 ARM GCC 7.2.1、Python 3 和 pyOCD 0.47.0。NetCheck 的 Keil 工程仍可单独运行。下列命令在仓库根目录执行。build/kernel.zip 的来源与校验沿用[阶段 6](stage6.md)。ARM GCC 的 bin 目录须在 PATH。生成时自动获取缺失的 CMSIS 5.9.0 GCC 适配头并校验 SHA256。

~~~powershell
$d='F:\视频2\【正点原子】探索者STM32F407开发板V3 资料盘(A盘)'
python firmware/stage7/prepare.py "$d" --kernel build/kernel.zip
python firmware/stage7/gcc_build.py
python -m venv build/dap
.\build\dap\Scripts\python.exe -m pip install pyocd==0.47.0
.\build\dap\Scripts\python.exe firmware/stage7/flash.py
~~~

最后一行仅检查 DAP 和芯片。默认设备包为 D:\Keil_Packs\.Download\Keil.STM32F4xx_DFP.3.1.1.pack，其他机器可给 flash.py 指定 --pack。确认只连接这一块 F407ZG 后关闭 Keil 调试和串口程序，双击 firmware/stage7/flash.bat 烧录。它会覆盖应用固件。脚本核对设备系列及容量，复位暂停后按扇区烧录并逐字节回读。看到 Verify OK 后检查 S4 和 TCP 实际数据。首次脚本只暂停 CPU，擦除超时，现场观察到向量表首字已擦除，SysTick 仍开启，芯片处于 LOCKUP。修订版在擦除前检查复位暂停状态及 SysTick。

## 正式固件的网络路径

启动时在 PG8 保持接收的情况下配置 PHY，随后 PA2 交还 USART2，运行期由采集任务独占 PA2，每次 A 站结束轮询、PG8 已回接收后，临时切换到 MDIO，读取链路和速度，立即恢复 USART2。单次管理寄存器读取超时上限约 200 μs。网络任务根据读数更新 MAC 速率和双工模式，断链时释放旧连接。MAC 数据通道使用其余 RMII 引脚。

首个集成版本启动时缩短了 PHY 等待时间，实机出现电脑端 10 Mbps、板端 MAC 为 100 Mbps 的情况，Ping 和 TCP 均失败。后续版本恢复资料盘的复位与协商等待时间并加入上述同步逻辑。

lwIP 2.1.3 采用 NO_SYS 和原始回调接口。只有网络任务调用收包、协议回调及定时器，ETH DMA 使用轮询模式。每次最多处理一圈描述符，延时两个 tick。采集任务在短临界区复制已完成轮次的设备快照，网络任务拷出两站数据后才组帧，TCP 不访问 USART2。详见[寄存器表](protocol.md)。

## 复现测试

关闭占用两个串口的程序。正式固件的实机测试命令均自带模拟站 B。按实测端口和有线 IP 替换参数。

~~~powershell
python tools/check_stage7.py --board COM5 --bus COM6 --local 169.254.75.133
python tools/check_link7.py --board COM5 --bus COM6 --local 169.254.75.133
~~~

第一条为 T09，模拟站先正常，再停止应答、恢复，验证串口与 TCP 快照、分段和连续请求、范围与数量异常、断开重连。第二条为 T07 网络中断，看到 Both stations and TCP ready 后仅拔网线 15 秒再插回，保持两站供电与 USB 不动。原始数据写入 logs。PC 端协议单测在 VS x64 Native Tools 命令行运行 tests\stage7\run.bat。

## T09 实机结果

ARM GCC 生成的正式镜像为 51672 字节。修订版烧录后回读一致，电脑端协商为 100 Mbps。A 为真实变送器，B 为电脑经 USB 转 RS485 模拟的从站。见[原始请求与响应](../tests/evidence/stage7/T09/tcp.txt)、[串口记录](../tests/evidence/stage7/T09/board.txt)和[汇总](../tests/evidence/stage7/T09/summary.json)。

| 事务号 | 操作与预期 | 实测 |
|---|---|---|
| 1 | 03 读取全部，两站正常 | A 为 15.7 ℃、47.0 %RH，B 为 23.5 ℃、55.0 %RH |
| 2 | 分两次发送 04 请求，读取 B | 返回与事务 1 一致的 B 站四个寄存器 |
| 3、4 | 连续发送越界和数量为零的读取 | 依次返回 83 02、83 03 |
| 5 | 模拟站停止应答，保留有效值 | B 状态 3，年龄 3 秒，温湿度与事务 1 相同，A 正常 |
| 6、7 | 恢复 B，再新建 TCP 连接 | 两次读取均为双站正常 |

四次全量读取与对应 S4 记录逐字段一致，T09 通过。拒绝写功能的行为只在 PC 端纯 C 测试中检查，实机只发读取请求。

## T07 网络中断实测

2026-12-28 在开发板与电脑直连环境执行。保持串口、传感器供电和模拟站运行，只拔插电脑端网线。预期两站采集继续，恢复后能重新读取 TCP 快照。现场确认电脑网卡断开，板端 PHY 的 BSR 为 7949。重连后电脑端协商为 100 Mbps，固件会话保持 3A5596FF9118116A。

| 项目 | A 真实变送器 | B 电脑模拟站 |
|---|---:|---:|
| 预热结束后成功轮数 / 总轮数 | 202/202 | 202/202 |
| 重试次数 | 0 | 0 |
| TCP 不可用期间成功采集次数 | 147 | 146 |
| 全记录最大成功采集间隔 | 1003 ms | 1015 ms |

从连续第三次 TCP 探测失败到首次重新成功统计断网期间的采集次数。断网前后两次成功 TCP 响应相隔约 149.1 秒，包含人工操作和链路恢复，不能据此推算插回后的恢复耗时。恢复首帧返回 A 为 16.0 ℃、43.6 %RH，B 为 23.5 ℃、55.0 %RH，状态均为 1，与同期串口一致。T07 网络中断项通过。

[汇总](../tests/evidence/stage7/T07net/summary.json) · [探测时间线](../tests/evidence/stage7/T07net/probes.json) · [串口](../tests/evidence/stage7/T07net/board.txt) · [TCP](../tests/evidence/stage7/T07net/tcp.txt)

在仓库根目录执行 `python tests/stage7/replay.py` 可离线回放 T09 和 T07net。回放依赖 pyserial，不占用串口。自动测试结束时模拟站进程同步退出，演示时重新运行 `python tools/slave.py --port COM6`。
