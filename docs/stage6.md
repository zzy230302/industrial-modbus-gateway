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

Keil AC6 6.24 构建通过，0 错误、0 警告。PC 模拟中断 7 项、Python 日志检查 4 项、C# 检查 14 项通过。软件检查包括阶段 3 历史记录回放、模拟诊断行、构造总线字节流、C# 解析与入库。历史回放不计作阶段 6 硬件验收。实机结果待记录。
