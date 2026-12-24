# 阶段 1 操作单

只连接电脑、USB 转 RS485 和一台变送器。开发板保持断开，无需烧录。

## 1. 先核对实物

拍清楚变送器完整型号、电压、接线标识、适配器输出和转换器端子。对照[厂家资料和参数表](hardware.md#3-资料)。手册包含纯 5V 版及 5～36V 版。**只有确认实物支持 12V、极性明确时才能按下图使用 12V 直流输出。** 若只有线色、无标签、版本不同或供电不明，先发照片，保持断电。不要根据线色猜极性。

## 2. 在电脑上验证软件

从开始菜单打开「x64 Native Tools Command Prompt for VS 2022」。依次执行

```bat
cd /d "C:\Users\Administrator\Documents\ChatGPT\春招\industrial-modbus-gateway"
python -m pip install -r tools\requirements.txt
tests\modbus\run.bat
python -m serial.tools.list_ports
```

应看到 `PASS: 31 C checks`、`Ran 7 tests` 和 `OK`，最后应显示 `test_real_frames` 通过。回放库与 Python 需要同为 64 位。记录插入转换器前的串口列表，空列表也正常。若找不到 cl，参考[阶段 0](setup.md)核对 C++ 桌面工作负载和命令行入口。

## 3. 接线和识别端口

拔下 USB 和适配器。按端子标识接低压侧，检查无散丝、无短接。转换器只接 A/B。

```text
适配器 DC 正极 ───────── 变送器 +
适配器 DC 负极 ───────── 变送器 -
USB 转 RS485 A / D+ ─── 变送器 A (485+)
USB 转 RS485 B / D- ─── 变送器 B (485-)
```

核对转换器自己的正负标识，标识冲突时先停。电源线不能接到数据端子。复核后插 USB，在「设备管理器 → 端口 (COM 和 LPT)」查看新增 COM 号，再运行 `python -m serial.tools.list_ports` 比对。未新增端口时发设备管理器截图和转换器型号。确认后给变送器供电，关闭串口助手等占用程序。

## 4. 先单读再连续读

把下列 COM7 换为新增端口。先执行第一条，看到温湿度且符合环境后再执行第二条。

```bat
python tools\read_sensor.py --port COM7
python tools\read_sensor.py --port COM7 --samples 30
```

默认参数来自 [zhongsheng.json](../tools/zhongsheng.json)。预期 TX 为 `01 04 00 00 00 02 71 CB`，正常 RX 为 9 字节，以 `01 04 04` 开头，随后是温度和湿度及 CRC。单次默认超时 200 ms，连续读取默认间隔 1000 ms，可传 `--timeout-ms` 和 `--interval-ms`。无自动重试，便于保留错误。若设备已改参数，先发依据，再用 `--config` 指定对应 JSON。

建议先采 30 次观察稳定性，次数是建议值。成功时检查输出是否为「成功 30 / 已尝试 30 / 计划 30」，并核对读数合理性。脚本打印每次运行的独立日志目录，路径为 `logs/<UTC时间>/`。发回连续读取的 **frames.jsonl、candidate.json、终端截图和接线照片**。全轮成功才生成最后一帧的候选文件。经人工核对设备、换算及稳定性后由开发者归档到 tests/golden/，完成验收后再打标签。

失败时发完整输出和已有日志。按供电、A/B、站号、波特率及校验位、功能码与地址依次排查，改线前拔掉 USB 和电源。连续两轮无进展就停止试错，汇总排除项、剩余假设与缺少的证据。

## 5. 测试记录

2026-12-23 本机 Windows，VS 2022 开发者命令行 17.6.3，Python 3.10.11，pyserial 3.5。执行上面的 run.bat。

| 范围 | 预期 | 实际 | 结论 |
|---|---|---|---|
| C 协议层，[源码](../tests/modbus/test_rtu.c) | 手册帧逐字节相符，错误不覆盖输出，边界正确 | PASS: 31 C checks | 通过 |
| Python 离线，[源码](../tests/modbus/test_sensor.py) | 换算、错误识别及候选文件策略正确 | Ran 7 tests，OK | 通过 |
| 真实变送器 | 连续读取稳定，核对原始帧与换算 | COM3 首帧成功，随后连续 30/30 次成功 | 通过 |

前两项单元测试使用手册样例和合成输入。T01 还需阶段 2 板端记录。

### 2026-12-24 电脑直连实测

中盛 DC 5～36V 变送器，用户万用表测得供电约 +12V。Windows 识别 CH340 为 COM3，驱动 3.8.2023.2。使用默认配置，站号 1，9600 8N1，功能码 04，从地址 0 读 2 个寄存器。

1. 执行 `python tools/read_sensor.py --port COM3`，[单独首帧](../tests/golden/first.json) 为 14.9 ℃、57.4 %RH。
2. 加 `--samples 30` 连续采集，目标间隔 1000 ms，超时 200 ms，无重试。[原始记录](../tests/golden/pc30.jsonl) UTC 10:37:56.124595 至 10:38:25.475290，温度 14.8～14.9 ℃，湿度 56.4～57.3 %RH。30 条均通过帧检查。该短测验证通信，未校准测量精度。
3. 选第 30 条为[基准](../tests/golden/zhongsheng.json)。运行 run.bat 时，[回放测试](../tests/modbus/replay.py) 用 ctypes 调用 PC 编译的 C 库，对首帧和连续 30 帧逐条核对请求、响应与寄存器，再用手册公式核对换算，31 条全部一致。
