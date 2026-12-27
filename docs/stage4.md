# 阶段 4 · Windows 上位机与验收

## 在这台电脑启动

1. 保持[阶段 3 接线](stage3.md)及传感器供电。已烧录 GatewayStage4 可以直接运行。关闭串口助手、旧模拟器和硬件测试程序。
2. 在仓库根目录打开 PowerShell，执行下列命令启动 B。窗口保持打开，退出时按 Ctrl+C。COM6 是这次实测的 USB 转 RS485，换电脑后先用第二个命令窗口运行 python -m serial.tools.list_ports -v 核对端口。

       python tools/slave.py --port COM6

3. 双击 desktop\Gateway\bin\Release\net8.0-windows\Gateway.exe。选择开发板 USB UART（本次 COM3），点“连接”。COM4 为 DAP，COM6 留给模拟器。
4. 查看“实时监测”，两站正常后应每秒更新。B 默认 23.5 ℃、55.0 %RH。停止模拟器后 B 连续三轮失败会离线，表格保留旧值，年龄增长，曲线留空。重启模拟器应自动恢复。无须购置第二台传感器。
5. “报文与错误”显示最近 500 条日志，取消自动滚动可暂停画面。错误按尝试计数。“历史记录”点“近1小时”，或选择设备、起止时间点“查询”。按本地时间左闭右开，显示最新 1000 条。“导出 CSV”导出筛选范围内全部数据，时间为 UTC。数据库在 %LOCALAPPDATA%\ModbusGateway\samples.db。
6. 点击“断开”会停止重连。串口打开失败或连续 5 秒无字节时，服务每隔 2 秒重试原端口。若系统分配了新端口，先断开再刷新选择。看到 S3 提示请核对固件版本。

## 从源码构建

Windows 10/11，x64 .NET 8 SDK（本机 8.0.420），首次还原需要 NuGet。SQLite 使用系统 winsqlite3。Python 依赖沿用阶段 3。以下命令在仓库根目录执行。

```powershell
$env:Path="C:\Program Files\dotnet;$env:Path"
dotnet build tests/stage4 -c Release
.\tests\stage4\bin\Release\net8.0-windows\Checks.exe
```

测试工程引用上位机，会同时生成两个程序。若需重建固件，执行 `python firmware/stage2/prepare.py "正点原子标准例程 HAL 库版本 ZIP 完整路径" --stage4`，用 Keil 打开 firmware/stage4/MDK/stage4.uvprojx，选 GatewayStage4，F7 编译、F8 下载，检查 Verify OK。SDK 和生成的工程留在本机。参见[串口协议](protocol.md)。

## 测试与证据

本次板端实测使用 F407、真实 A 和 Python 模拟 B。测试库与用户库分离。关闭上位机和模拟器，逐个运行以下模式，脚本自行启动并关闭 B。每次输出在 logs/stage4-时间戳。历史验收记录在 [tests/evidence/stage4](../tests/evidence/stage4/)。

`python tests/stage4/hardware.py cycles COM3 COM6` 中的 cycles 可替换为下表的模式。resets 模式看到 RESET 0 后手动短按 RESET 10 次，每次间隔至少 5 秒，限时 6 分钟。RESET 0 只作基线。

| 测试 | 操作与预期 | 本次结果及记录 |
|---|---|---|
| T05 软件回放 | Checks.exe 用采集样本及构造坏行、超长行、拆包、粘包和重复帧，预期拒绝错误并恢复，跨连接去重 | 13 项通过，含 7 条错误输入、历史查询、CSV、曲线断点、界面状态及日志上限。[T05.txt](../tests/evidence/stage4/T05.txt) |
| T06 cycles 实机 | C# 串口服务循环打开、等两站成功入库、关闭 | [10/10](../tests/evidence/stage4/cycles.txt) |
| T06 resets 实机 | 保持串口打开，要求每次有 BOOT、新会话和两站成功入库 | [10/10](../tests/evidence/stage4/resets.txt) |
| retry 实机 | 测试程序占用 COM3，收到打开失败事件后释放，预期无需手动重连 | [约 2 秒后打开并收到两站](../tests/evidence/stage4/retry.txt) |
| ui 实机 | 自动操作 WinForms 连接按钮，让 B 超时再恢复，随后断开串口 | [正常/离线 → 正常/正常 → 未连接/未连接](../tests/evidence/stage4/ui.txt) |

开关十次调用与界面相同的串口服务。ui 单独验证控件和真实数据。端口占用测试不覆盖物理 USB 拔插。
