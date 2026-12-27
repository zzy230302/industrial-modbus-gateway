# 工业设备数据采集终端（STM32F407 + RS485 Modbus RTU + C# 上位机）

> 状态：**阶段 7（以太网只读快照，T09 和 T07 断网测试已通过）**。本 README 是草稿，会随阶段推进更新。
> 文中所有测试数字都来自真实运行记录；仿真结果和实测结果分开标注。电脑直连变送器连续读取 30/30 次成功，见[实测记录](docs/stage1.md#5-测试记录)。

## 这是什么

一个可以实际运行和演示的小型工业数据采集终端：

```
真实温湿度变送器 A ──┐
                    ├─ RS485 / Modbus RTU ── STM32F407（主站，轮询）
电脑模拟从站 B ──────┘                       ├─ USB 串口 ── C# WinForms 上位机 ── SQLite
                                           └─ 以太网 ── Modbus TCP 服务端（只读快照）
```

- **固件**：按配置表轮询多个 Modbus RTU 从站（功能码 03/04），CRC 校验、超时、重试、离线判定与自动恢复；FreeRTOS 多任务；以太网 Modbus TCP 只读寄存器。
- **上位机**：串口连接管理、实时状态表、温湿度曲线、原始报文与错误统计、SQLite 历史与 CSV 导出、自动重连。
- **工具与测试**：Python 从站模拟器（可注入故障）、协议层 PC 端单元测试、硬件在环测试脚本。

本项目只读取设备数据，不对设备做写操作，不涉及市电。

## 仓库结构

| 目录 | 内容 |
|---|---|
| `firmware/` | STM32F407 固件（板级 / 协议层 / 采集层 / 数据层） |
| `desktop/` | C# WinForms 上位机 |
| `tools/` | Python 工具：直连读传感器、从站模拟器、错误注入 |
| `tests/` | PC 端单元测试、基准帧 `golden/`、硬件在环测试 |
| `docs/` | 环境安装、通信协议、寄存器表、测试报告、各阶段讲解 |
| `demo/` | 演示视频脚本、硬件照片 |

## 硬件

| 名称 | 说明 |
|---|---|
| 开发板 | 正点原子「探索者」STM32F407ZGT6 |
| 下载器 | DAP（CMSIS-DAP） |
| 传感器 | 中盛科技 RS485 温湿度变送器（SHT30，Modbus RTU，5～36V） |
| 电源 | 12V/1A 适配器（给变送器供电） |
| 转换器 | 工业级 USB 转 RS485 模块 |

购买清单（含搜索词）、接线方案、到货检查清单见 [docs/hardware.md](docs/hardware.md)。

## 快速开始

阶段 7 的[构建与实机记录](docs/stage7.md)、[寄存器表](docs/protocol.md)和[实现讲解](docs/walkthrough/阶段7.md)适用于探索者 V3。正式固件使用 ARM GCC 和 DAP 烧录，直连地址为 169.254.75.30，端口为 502。读取偏移 0 起的 8 个寄存器即可取得两站快照。

已烧录时先运行 `python -m serial.tools.list_ports -v` 核对端口。本轮演示用 `python tools/slave.py --port COM6` 启动模拟站 B，上位机连接 COM5。运行自动验收前先关闭这两个程序，验收脚本会自行启动模拟站。

阶段 6 详见[FreeRTOS 构建和实机验收步骤](docs/stage6.md)及[任务与中断讲解](docs/walkthrough/阶段6.md)。

阶段 4 见[上位机启动与验收](docs/stage4.md)、[上报协议](docs/protocol.md)和[代码讲解](docs/walkthrough/阶段4.md)。

阶段 3 见[双站接线、Keil 工程和 T02～T04](docs/stage3.md)。

阶段 2 请先核对[引脚、跳线与烧录步骤](docs/stage2.md)。

阶段 1 请按[电脑直连操作单](docs/stage1.md)核对供电版本、运行测试并采集日志。

### 阶段 0

1. 按 [docs/setup.md](docs/setup.md) 安装软件。
2. 验证 C 编译环境：见 [tests/env_check/README.md](tests/env_check/README.md)。
3. 验证 WinForms 环境：见 [desktop/EnvCheck/README.md](desktop/EnvCheck/README.md)。

## 文档索引

- [软件安装清单](docs/setup.md)
- [硬件配置与接线](docs/hardware.md)
- [项目需求与施工规则（原始提示词）](docs/project-prompt.md)
- [阶段讲解](docs/walkthrough/)

## 进度

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 仓库与环境 | 已完成 |
| 1 | 电脑直连传感器 + 协议层 | 已完成 |
| 2 | STM32 读传感器 | [已完成，T01 通过](docs/stage2.md#t01-判定与记录) |
| 3 | 轮询状态机 + 故障处理 | [已完成](docs/stage3.md) |
| 4 | C# 上位机 | [已完成](docs/stage4.md) |
| 5 | v0.1 发布 | 发布材料暂缓 |
| 6 | FreeRTOS + USART2 接收中断 | [已完成](docs/stage6.md) |
| 7 | 以太网 + Modbus TCP | [已完成](docs/stage7.md) |
| 8 | 长稳测试与 v1.0 | 未开始 |
