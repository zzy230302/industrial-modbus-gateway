# desktop/EnvCheck —— WinForms 环境验证（阶段 0）

一个最小 WinForms 程序：显示 .NET 版本和本机串口列表。它同时验证三件事：
VS 能编译 WinForms、NuGet 能联网还原包（`System.IO.Ports`）、串口驱动是否生效。

## 运行步骤（Windows）

1. 双击 `EnvCheck.csproj`（或在 VS 2022 里 *文件 → 打开 → 项目/解决方案* 选它）。
2. 第一次打开时 VS 会自动还原 NuGet 包，右下角状态栏显示「还原完成」后再继续。
3. 按 **F5**（或顶部绿色 ▶ EnvCheck）。
4. **成功的样子**：弹出窗口，第一行 `.NET 运行时 : .NET 8.x.x`。
5. 用 USB 线把开发板的 **USB_UART** 口接到电脑，点「刷新串口列表」，应该多出一个 `COMx`。
   再插上 USB 转 RS485 模块点刷新，应该又多一个。

把窗口截图回报给我（插着两个 USB 设备时的那张）。

## 命令行方式（可选）

```
cd desktop\EnvCheck
dotnet run
```
