# 软件安装清单（Windows 10/11）

按顺序装。每一项写了**下载地址**、**安装时要选什么**和**怎么确认装好了**。
版本号写的是「不低于」；装更新的版本一般没问题，装完把实际版本号回报给我，记录到本文末尾的表里。

> 下载地址如果打不开或者页面改版了，告诉我你看到的页面，我再给你新的路径。不要从第三方网盘下载这些工具。

---

## 1. Git for Windows（≥ 2.40）

- 下载：https://git-scm.com/download/win （选 64-bit Git for Windows Setup）
- 安装选项（其余保持默认）：
  - *Adjusting your PATH environment*：选 **Git from the command line and also from 3rd-party software**
  - *Configuring the line ending conversions*：选 **Checkout Windows-style, commit Unix-style line endings**（仓库里还有 `.gitattributes` 兜底）
- 确认：打开「命令提示符」，运行 `git --version`，能打印版本号。
- 装完后克隆仓库：
  ```
  cd %USERPROFILE%\Documents
  git clone https://github.com/zzy230302/industrial-modbus-gateway.git
  ```

## 2. Python 3（≥ 3.11）

- 下载：https://www.python.org/downloads/windows/ （选 Windows installer (64-bit)）
- 安装第一页**必须勾选 Add python.exe to PATH**，然后点 Install Now。
- 确认：新开一个命令提示符，运行 `python --version`。
- 装串口库（阶段 1 要用）：
  ```
  python -m pip install pyserial
  ```
  确认：`python -m serial.tools.list_ports` 能运行（没插设备时输出为空是正常的）。

## 3. Visual Studio 2022 Community（≥ 17.8）

- 下载：https://visualstudio.microsoft.com/zh-hans/vs/community/
- 在 Visual Studio Installer 的「工作负荷」页勾选**两项**：
  - **.NET 桌面开发**（写 C# WinForms 上位机）
  - **使用 C++ 的桌面开发**（提供 `cl.exe` C 编译器，用来在电脑上跑固件协议层的单元测试）
- 「单个组件」页不用额外勾选。17.8 及以后的版本自带 .NET 8 SDK。
- 确认：开始菜单里能找到 **Developer Command Prompt for VS 2022**；在里面运行 `cl` 能打印编译器版本，运行 `dotnet --version` 打印 `8.x` 或更高。

## 4. Keil MDK（uVision 5）+ STM32F4 器件包

### 为什么选 Keil 而不是 STM32CubeIDE（我的建议，由你拍板）

| 对比项 | Keil MDK | STM32CubeIDE |
|---|---|---|
| 正点原子例程 | 全部是 Keil 工程，直接打开 | 需要自己迁移 |
| DAP 下载器 | 原生支持 CMSIS-DAP，选一下就能用 | 要通过 OpenOCD 配置，容易卡住 |
| 代码体积限制 | 免费的 MDK-Lite 限 32KB；**MDK Community 版（非商业用途免费）无限制** | 无限制 |
| 价格 | Community 版免费，需要注册激活 | 免费 |

结论：**用 Keil**。原因是正点原子的原理图、例程、教程都围绕 Keil，碰到硬件问题能直接拿例程对照；DAP 在 Keil 里零配置。
体积方面：阶段 0～5 的裸机程序预计远小于 32KB，MDK-Lite 就够；阶段 6～7 加了 FreeRTOS 和 LwIP 会超过 32KB，那时需要 Community 许可证。**现在就去激活 Community 许可证**，激活遇到问题告诉我，最坏情况下后期整体迁到 CubeIDE（CubeMX 可以同时生成两种工程，代码不受影响）。

### 安装步骤

1. 下载 MDK：https://www.keil.arm.com/mdk-community/ （页面上有下载入口和 Community 许可证说明；如果跳转到 keil.com 要填表，照填，用途选非商业/学习）。
2. 安装路径**不要有中文和空格**，例如 `C:\Keil_v5`。
3. 安装完会自动打开 **Pack Installer**：左侧搜索 `STM32F407ZG`，右侧找到 **Keil::STM32F4xx_DFP**，点 Install。
   - 如果 Pack Installer 下载很慢，可以从 https://www.keil.arm.com/packs/ 搜 `STM32F4xx_DFP` 下载 `.pack` 文件，双击安装。
4. 激活许可证：uVision 菜单 *File → License Management*，按 Community 页面的说明操作。截图 License Management 窗口回报给我。

### 驱动

- **DAP 下载器**：CMSIS-DAP 在 Win10/11 上免驱，插上后在「设备管理器」的「人体学输入设备」或「通用串行总线设备」里能看到。
- **开发板 USB 转串口（CH340）**：下载 https://www.wch.cn/downloads/CH341SER_EXE.html ，运行后点「安装」。用 USB 线连开发板的 **USB_UART** 口（不是 USB_SLAVE 口），设备管理器「端口 (COM 和 LPT)」里出现 `USB-SERIAL CH340 (COMx)` 即成功。
- **USB 转 RS485 模块**：插上后看设备管理器。出现 COM 口就不用装；如果显示带黄色感叹号的未知设备，右键 → 属性 → 详细信息 → 硬件 ID，把内容回报给我，我告诉你装哪个驱动。

## 5. STM32CubeMX（≥ 6.10）

- 下载：https://www.st.com/zh/development-tools/stm32cubemx.html （需要注册 ST 账号或留邮箱获取下载链接）
- 安装路径同样**不要有中文和空格**。
- 首次打开后：菜单 *Help → Manage embedded software packages*，展开 **STM32F4**，勾选最新版本点 *Install*。
- 确认：*File → New Project*，在 Part Number 里搜 `STM32F407ZGT6` 能搜到。

---

## 6. 硬件冒烟测试：Keil 识别 DAP + 烧录正点原子跑马灯例程

这一步确认「Keil → DAP → 板子」整条链路是通的，阶段 2 之前必须过。

1. 接线：DAP 下载器的排线插到板子的 **JTAG/SWD** 口（缺口方向对准）；DAP 的 USB 插电脑。
   板子另用一根 USB 线接 **USB_UART** 口供电，打开板上的电源开关，电源指示灯亮。
2. 在正点原子资料里找到 **实验1 跑马灯**（HAL 库版本），打开 `USER` 目录下的 `.uvprojx` 文件。
3. 点工具栏的魔术棒图标（Options for Target）→ **Debug** 页：
   - 右上 *Use* 选 **CMSIS-DAP Debugger**，点旁边 **Settings**；
   - *Port* 选 **SW**，右侧 *SW Device* 表格里出现一行 `IDCODE 0x2BA01477`、`Device Name ARM CoreSight SW-DP` 就是识别成功。**截图这个窗口**。
   - 切到 **Flash Download** 页，勾选 *Reset and Run*，下方算法列表里应有 `STM32F4xx 1MB Flash`（没有就点 Add 添加）。
4. 按 **F7** 编译（Build Output 最后一行 `0 Error(s)`），按 **F8** 下载。
5. **成功的样子**：Build Output 出现 `Flash Load finished`，板子上的 LED 开始闪烁。

失败时回报：Settings 窗口截图 + Build Output 全文。

---

## 安装记录（由你回报后我填写）

| 软件 | 版本 | 确认方式 | 结果 |
|---|---|---|---|
| Git | | `git --version` | |
| Python | | `python --version` | |
| pyserial | | `python -m pip show pyserial` | |
| Visual Studio 2022 | | 帮助 → 关于 | |
| MSVC (cl) | | Developer Command Prompt 里 `cl` | |
| .NET SDK | | `dotnet --version` | |
| Keil MDK | | Help → About uVision | |
| STM32F4xx_DFP | | Pack Installer | |
| STM32CubeMX | | Help → About | |
| CH340 驱动 | | 设备管理器 COM 号 | |
