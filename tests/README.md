# tests/

| 目录 | 内容 |
|---|---|
| `env_check/` | 阶段 0：验证 C 编译环境的最小程序 |
| [evidence/stage2/](evidence/stage2/) | 阶段 2 的断电预检、通电预读和连续 100 次实测记录 |
| `golden/` | 阶段 1：标准请求帧 / 响应帧 / 换算结果基准（来自真实传感器） |

[协议层和直读工具测试](modbus/)的运行步骤见[阶段 1 操作单](../docs/stage1.md)。

[阶段 3 离线测试](stage3/) 与[硬件验收步骤](../docs/stage3.md)。

[阶段 3 硬件记录](evidence/stage3/) 可用 `python tests/stage3/replay.py` 离线复核，包含 T02、T03 和 T04。
