# 阶段 2 · 探索者 V3 单设备读取

## 引脚占用表

已核对资料盘 A 的 EXPLORER_V3.4.pdf 和 EXPLORER_V3.5.pdf 第 3、4、6 页、硬件参考手册 §2.1.8、§2.1.10、§2.1.31、实验 26 的 rs485.h、usart.h、main.c。下列引脚和跳线在这两版图纸上一致。板上实测已确认 USB_UART 与 RS485 收发正常，未单独确认 PCB 小版本。

| 信号 | F407ZGT6 | 用途与接法 |
|---|---|---|
| USART2_TX | PA2，AF7 | P4 的 3–5，接 U6 的 DI，原理图网名 RS485_RX |
| USART2_RX | PA3，AF7 | P4 的 4–6，接 U6 的 RO，原理图网名 RS485_TX |
| RS485_RE | PG8，推挽输出 | 直连 U6 的 DE 和低有效 /RE。低收、高发，复位后初始化为低。与 NRF_IRQ 共用，勿装无线模块 |
| USART1_TX | PA9，AF7 | P10 的 3–4，接 CH340C RXD |
| USART1_RX | PA10，AF7 | P10 的 1–2，接 CH340C TXD |
| SWDIO、SWCLK | PA13、PA14 | DAP，SWD 模式 |
| HSE | PH0、PH1 | 8 MHz 晶振，PLL M=8、N=336、P=2、Q=7 |
| BOOT0 | B0 | 选 0，从 Flash 启动。B1 可保持原位 |

P4 的网名以收发器为参照。根据图纸编号和板上丝印定位，勿凭照片左右判断。两排短接关系如下，方括号内各用一个跳线帽。

```text
P4（选择 485）       P10（USB_UART）
  1      2           [1 — 2]
 [3]    [4]          [3 — 4]
  |      |
 [5]    [6]
```

## 工程

[board.c](../firmware/stage2/board.c) 配置 AHB 168 MHz、APB1 42 MHz、APB2 84 MHz、SysTick 1 ms、USART1 115200 8N1、USART2 9600 8N1 和 IWDG（LSI 标称 32 kHz，64 分频，重装 1999，约 4 秒）。每轮结束喂狗，包括正常返回的传感器超时。断点暂停过久可能触发看门狗复位。

[main.c](../firmware/stage2/main.c) 每秒请求站 1 的 04 输入寄存器 0、1，响应超时 200 ms，参数依据[阶段 1 基准](../tests/golden/zhongsheng.json)。单设备、无重试。调试行供本阶段验收使用。传感器错误只打印错误和原始数据。

本机已生成并编译 [Keil 工程](../firmware/stage2/MDK/gateway.uvprojx)（仅本地存在）。[CubeMX 配置](../firmware/stage2/cubemx/Explorer.ioc) 依据资料盘的 6.2.0 模板字段编写，独立存放，未在 CubeMX GUI 中导入验证。实际编译使用 HAL 手写初始化和厂家启动文件。无需重新生成 CubeMX 代码。

### 从干净仓库复现

使用 MDK 5.43、Arm Compiler 6.24、Keil.STM32F4xx_DFP 3.1.1，Python 3.10 和 pyserial 3.5。在仓库根目录运行下列 PowerShell 命令。若已生成工程可跳过。重新运行 prepare.py 会覆盖本地 MDK 工程设置，先关闭该工程。

```powershell
python -X utf8 firmware/stage2/prepare.py "F:\视频2\【正点原子】探索者STM32F407开发板V3 资料盘(A盘)\4，程序源码\2，标准例程-HAL库版本.zip"
```

脚本只读取压缩包，提取实验 26 的 CMSIS、HAL 和工程模板到被忽略的 SDK、MDK 目录，切换到 AC6 并替换工程文件清单。仓库只提交项目源码和生成脚本。若换电脑，替换命令中的资料盘路径。

## 实物操作

1. 先拔掉变送器电源、转换器 USB 及开发板电源。拍开发板正面全图和 P4、P10、BOOT 近照，确认板号和方向后再动跳线。
2. 将 P4 和 P10 配置为上表所示，确认 B0 为 0。把黄、绿线从外置 USB 转换器拆下，接开发板标有 RS485 的两位端子。黄线 A 对 A，绿线 B 对 B。变送器红黑线保留原来的独立 12V 供电，暂不插电。12V 不接到板上通信端子。外置转换器整个阶段保持断开。
3. 复核接线无散丝、无短接。沿用阶段 0 已验证的 DAP 排线和方向，接板上 JTAG/SWD。用数据线连接板上标 **USB_UART** 的 Type-C 口与电脑，避开 USB_SLAVE。只接本阶段必要外设，打开板上电源，接通 DAP 的 USB。确认板子电源指示灯亮。
4. 打开 gateway.uvprojx，目标选 Gateway。按 F7 编译。按 Alt+F7 → Debug → CMSIS-DAP Debugger → Settings，端口选 SW，确认可见目标芯片。Utilities 采用调试器烧录，Flash Download 算法应为 STM32F4xx 1 MB。若识别不到芯片，发设置页截图并暂停。
5. 确认可以覆盖当前板上的程序后按 F8 下载，检查输出有编程、校验成功记录。给变送器通电，等 3 秒后按一次板上 RESET。发 Keil 输出截图并告知已复位。不要同时打开其他串口助手。
6. 开发者重新识别开发板 COM，执行下列命令，COM7 代表实际板载串口。外置转换器也可能是 CH340，不能沿用之前的 COM3 假设。

```powershell
python -m serial.tools.list_ports -v
python tools/check_stage2.py --port COM7
```

约 100 秒内不复位、不插拔。脚本只读，日志保存在 logs/stage2-*.log。出现失败保留全部日志，先按 TX、P4/P10、PG8、串口参数排查。连续两轮无进展则暂停并列出证据。

## T01 判定与记录

- TX 必须逐字节等于 `01 04 00 00 00 02 71 CB`。RX 必须站号、功能码、长度和 CRC 正确。温湿度会变化，实时响应的数据区和 CRC 允许随读数改变；相同原始帧的解析值必须一致。上位脚本独立换算，再与板上打印的十分位整数逐条比对。固定样本的逐字节比对已在电脑离线回放中执行。
- 连续 100 条序号递增且无错误，才输出 PASS 100/100。中途重启、串口超时、坏帧、换算不符均失败。启动时可能因 USB_UART 握手复位，正常启动提示仅在首条数据前允许。
- 2026-12-24，Keil 全量编译为 0 错误、0 警告，Code 8176、RO 576、RW 12、ZI 2164 字节。输出 MDK/Objects/gateway.hex。
- Windows 的 VS 2022 x64 开发者命令行执行 `tests\stage2.bat`，4 组离线测试通过。覆盖 31 帧 PC 实采数据回放、合成负温、异常帧和 100 条模拟序列校验。该测试替代了硬件收发函数，无法验证电气连接、真实时序或看门狗。
### 2026-12-27 板端实测通过

Keil 下载输出显示 Programming Done、Verify OK 和 Application running。板载 CH340 为 COM5，115200 8N1。外部变送器经板载 RS485 连接，9600 8N1。测试固件来自提交 2b78e30。

| 过程 | 原始记录 | 实测 |
|---|---|---|
| 变送器未供电 | [预检](../tests/evidence/stage2/unpowered.txt) | 序号 22～27 均报 TIMEOUT，符合预期 |
| 通电后预读 | [首批响应](../tests/evidence/stage2/powered.txt) | 序号 137～140 全部有效，第一条 17.8 ℃、46.1 %RH |
| 正式 T01 | [完整日志](../tests/evidence/stage2/T01.txt) | 序号 144～243，连续 100/100 通过 |

执行 `python tools/check_stage2.py --port COM5`。正式窗口为 UTC 00:11:30.669757 至 00:13:09.658609，首末条相隔 98.989 秒。99 个上位机接收间隔为 0.994～1.007 秒（四舍五入）。温度 17.8～17.9 ℃，湿度 42.5～45.3 %RH。全部请求与阶段 1 基准一致，响应 CRC、站号、功能码、长度和换算均通过，未见超时、漏号、重复或中途复位。两次预检单独记录，三个窗口之间未采集的时段不参与统计。

电脑通过 USB_UART 收取板端打印的原始帧并独立解码。未做总线波形测量、传感器精度校准或强制看门狗复位测试。后续可运行 `tests\stage2.bat` 离线复核归档的 100 条记录。

### 干净副本复核

2026-12-24 使用暂存文件的干净副本，从原始 HAL ZIP 重新生成工程，Keil 再次编译通过。两份 HEX 完全一致，SHA-256 为 `1D7EC346DBFE98C670C469F97052F34082D0CA132F2A2907BC20D6DDFAE75253`。阶段 1 的 31 项 C 检查、7 个 Python 测试和实测帧回放，以及阶段 2 的 4 组离线测试均通过。
