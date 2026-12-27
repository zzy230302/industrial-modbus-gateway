# 阶段 6 · FreeRTOS 与串口接收中断

从 stage-4 迁移，v0.1 发布材料按计划推迟。不改变传感器参数、接线和 S4 数据帧。当前工程使用 RXNE 和 IDLE 中断，未启用 DMA。

## 构建

在仓库根目录运行 PowerShell。使用 Keil AC6 和阶段 2 的[资料盘与配置](stage2.md)。从 FreeRTOS 官方仓库下载 V11.2.0 对应提交的 ZIP。生成脚本核对 SHA256 后提取内核、Cortex-M4F 移植文件和许可证到本机 SDK 目录。

```powershell
New-Item -ItemType Directory -Force build | Out-Null
curl.exe -fL https://codeload.github.com/FreeRTOS/FreeRTOS-Kernel/zip/0adc196d4bd52a2d91102b525b0aafc1e14a2386 -o build/kernel.zip
$d='F:\视频2\【正点原子】探索者STM32F407开发板V3 资料盘(A盘)'
python firmware/stage2/prepare.py "$d\4，程序源码\2，标准例程-HAL库版本.zip" --stage6 build/kernel.zip
$env:Path="C:\Program Files\dotnet;$env:Path"
dotnet build tests/stage4 -c Release
```

关闭上位机、串口助手和模拟器。打开 firmware/stage6/MDK/stage6.uvprojx，目标 GatewayStage6，F7 编译、F8 下载并检查 Verify OK。保持传感器、两只 USB 串口和 DAP 原接线。若烧录失败，请保存 Keil 输出全文。需要回退时重新烧录阶段 4 工程。

可在 VS 的 x64 Native Tools 命令行中运行 tests\stage6\run.bat，使用模拟寄存器测试中断代码及计时器回绕。无需串口。

## 验收操作

端口仅为本机示例。COM3 是板载 USB UART，COM6 是模拟站 B。各项单独运行，不可同时占用串口。硬件脚本内置模拟器，测试时不要手动启动 slave.py。日志写入 logs 下各自的时间戳目录。

```powershell
python tests/stage6/test_logs.py
.\tests\stage4\bin\Release\net8.0-windows\Checks.exe
python tools/check_stage3.py T04 --board COM3 --bus COM6 --stage6
python tools/check_stage6.py --board COM3 --bus COM6
python tools/check_stage3.py T02 --board COM3 --bus COM6 --stage6
python tools/check_stage3.py T03 --board COM3 --bus COM6 --stage6
python tests/stage4/hardware.py cycles COM3 COM6
python tests/stage4/hardware.py resets COM3 COM6
python tests/stage4/hardware.py retry COM3 COM6
python tests/stage4/hardware.py ui COM3 COM6
```

- T04 注入 CRC、截断、异常和超时。检查错误分类、重试与快照保留。
- T07 读取双方正常帧和 D6 后关闭 COM3 约 30 秒。COM6 同时记录 A 请求和有效响应、B 请求并模拟应答。每站要求至少 29 次、最大间隔小于 2 秒，重开后必须同一会话、两站恢复上报。时间来自 PC 的单调时钟。该测试不覆盖网络断连或队列满。
- T02 每站 1000 轮，约 17 分钟。中途保持连接，观察 D6 和序号连续性。
- T03 看到断电提示才拔传感器 A 的独立 12V 圆头，看到恢复提示再插回。不要动板子和 USB。B 最大间隔须小于 2 秒。
- T05、T06 操作与[阶段 4](stage4.md)一致。仅 resets 需要看到 RESET 0 后短按 RESET 十次，每次至少间隔 5 秒。

## 当前验证范围

Keil AC6 6.24 构建通过，0 错误、0 警告。PC 模拟中断 7 项、Python 日志检查 4 项、C# 检查 14 项通过。软件检查包括阶段 3 历史记录回放、模拟诊断行、构造总线字节流、C# 解析与入库。历史回放不计作阶段 6 硬件验收。

## 阶段 6 实机记录

受测对象为探索者 F407、真实温湿度变送器 A 和 Python 模拟站 B。回放命令为 `python tests/stage6/replay.py`，只读归档，不访问串口。下列数据来自阶段 6 固件。诊断字段见[协议说明](protocol.md)。

| 项目 | 实测结果 | 证据 |
|---|---|---|
| T02 双站轮询 | 真实 A、模拟 B 各 1000/1000 成功，均无重试。A 平均轮耗时 26.468 ms，最大 30 ms，最大刷新间隔 1004 ms。B 平均轮耗时 34.226 ms，最大 52 ms，最大刷新间隔 1021 ms | [统计](../tests/evidence/stage6/T02/summary.json)、[原始记录](../tests/evidence/stage6/T02/board.txt) |
| T03 故障隔离 | A 有 35 轮失败，恢复供电后无需复位。B 在统计窗口内 57/57 成功，最大间隔 1017 ms，低于 2000 ms | [统计](../tests/evidence/stage6/T03/summary.json) |
| T04 故障注入 | B 检出 CRC 3 次、截断 2 次、异常码 2 次、超时 2 次，错误期间最后有效值未被覆盖，恢复正常。A 在窗口内 6/6 成功 | [统计](../tests/evidence/stage6/T04/summary.json) |
| T05 软件回放 | 14 项检查通过，含 D6 诊断隔离 | [输出](../tests/evidence/stage6/T05.txt) |
| T06 串口与复位 | 开关 10/10，手动复位后 10 个新会话均已接收两站并入库。占用释放后约 2 秒重连。界面区分离线和断开 | [开关](../tests/evidence/stage6/T06/cycles.txt)、[复位](../tests/evidence/stage6/T06/resets.txt)、[入库导出](../tests/evidence/stage6/T06/reset-db.txt)、[重连](../tests/evidence/stage6/T06/retry.txt)、[界面](../tests/evidence/stage6/T06/ui.txt) |
| T07 串口停止读取 | COM3 关闭 30 秒，COM6 独立观察到 A 请求及有效应答 30 组、B 请求 30 次。按 PC 单调时钟统计两站最大间隔均为 1000 ms。重连后会话未变，双站正常 | [统计](../tests/evidence/stage6/T07/summary.json)、[总线字节流](../tests/evidence/stage6/T07/tap.txt) |

T02 在预热结束后统计各站 1000 轮。刷新间隔取同站相邻成功报文的板端 ms 差值。193 条 D6 中，采集、上报、看门狗任务的历史最小剩余栈分别为 695、574、229 个 32 位字。队列峰值 1/8，累计丢弃 0，发送错误 0。以上只代表本次运行，不能代替长稳测试。

## 调试与记录边界

- 首版收到 BOOT stage4 IWDG。一次串口排查后 DAP 显示位于系统引导程序，手动复位后定位到 USART2 中断内 FreeRTOS 断言。首次烧录镜像与本地 HEX 一致。AIRCR 的 PRIGROUP 为 5，资料盘 HAL_Init 采用 NVIC_PRIORITYGROUP_2，调用 FromISR 时未通过 vPortValidateInterruptPriority。阶段 6 在 HAL_Init 后显式设置并回读 NVIC_PRIORITYGROUP_4，保留内核断言。重新编译烧录后 DAP 比对 16664 字节一致，收到两站 S4 和 D6。打开板载串口前先禁用 DTR 和 RTS。
- T03 首次记录在 A 恢复前达到 180 秒上限，丢失部分记录。扩大人工操作窗口至 600 秒后独立重跑，表中使用完整重跑数据。
- T06 有两次复位中断了上一行，BOOT 接在残帧后。旧测试程序只识别独立 BOOT，在线计数到 8。确认 10 个新会话后手动结束该测试进程，原日志没有 PASS 结束标记。SQLite 完整性检查为 ok。离线回放将包含 BOOT 的残行排除在样本外，按 CRC 正确的新会话逐条比对原始上报和 SQLite 成功记录。除基线外，每个新会话均有序号 1 的 A 站和序号 2 的 B 站成功数据。测试程序已补充对行尾 BOOT 的识别，修订后未重复手动按键。计数以会话恢复为准，不按 BOOT 行数统计。
- T07 仅验证串口读取停止时采集连续。没有主动制造队列溢出，未测网络中断。网络属于阶段 7，长稳测试属于阶段 8。
