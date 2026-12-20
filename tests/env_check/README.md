# tests/env_check —— C 编译环境验证（阶段 0）

## Windows（主力）

1. 开始菜单打开 **Developer Command Prompt for VS 2022**（不是普通的命令提示符）。
2. 进入本目录并运行：
   ```
   cd /d %USERPROFILE%\Documents\industrial-modbus-gateway\tests\env_check
   build_and_run.bat
   ```
3. **成功的样子**：最后一行是 `ENV CHECK PASSED`，并且 `byte order : little-endian`、
   `register 0x0102 on the wire: 01 02`。

失败时把整个窗口的输出截图或复制给我。

## macOS（备用）

```
./build_and_run.sh
```
