# 阶段 4 串口协议 S4

开发板 USART1 经 USB UART 单向上报，115200、8N1，无流控。上位机不发送命令。选用 ASCII 行，便于直接查看原始帧、按换行重新同步并复用阶段 3 日志。增加行校验和启动会话号，分别用于发现传输错误和区分复位后的同号数据。

## 实测样例

```text
S4 D57AA0CB372C55BB seq=630 ms=164026 id=1 try=1 done=1 result=OK ex=00 state=1 fail=0 valid=1 temp=179 rh=425 age=0 cost=25 max=433 errors=0 tx=01040000000271CB rx=01040400B301A9CB8D*9544
```

固定顺序，单空格分隔。对 S4 首字节到星号前的所有 ASCII 字节算 CRC16/Modbus（初值 FFFF，反射多项式 A001），星号后写四位大写十六进制数，再发 CRLF。上位机兼容 LF，正文含校验最多 960 字节，超长则丢到下一 LF。内层 RTU 的 CRC 按低字节在先。BOOT stage4、BOOT stage4 IWDG、CONFIG ERROR、SESSION ERROR 仅用于诊断，不入库。

| 字段 | 含义 |
|---|---|
| S4 后 16 位十六进制 | 两个硬件随机数拼成会话号，启动或序号耗尽时更新。随机源异常停止采集并报告错误 |
| seq / ms | 全站共用、每次尝试递增的序号，从 1 开始。ms 为板上毫秒计数，可回绕 |
| id / try / done | 1 真实、2 模拟。尝试编号从 1 起。0 表示还有重试，1 表示本轮结束 |
| result / ex | OK、TIMEOUT、CRC、TRUNCATED、EXCEPTION、FRAME、TX、UART、OVERFLOW、DEADLINE。ex 为两位十六进制异常码 |
| state / fail | 0 未知、1 正常、2 异常、3 离线，fail 为连续失败轮数 |
| valid / temp / rh / age | 是否已有有效值、最近温度和湿度的十倍整数、数据年龄毫秒。无有效值时年龄为 4294967295，三项入库为 NULL |
| cost / max / errors | 本轮累计耗时、该站最大轮耗时（毫秒）、该站对应错误计数 |
| tx / rx | 原始 RTU 十六进制串，空响应保留 rx= |

两站均以 9600 8N1 读功能码 04、起始地址 0、数量 2。寄存器 0 的原值 t 达到 10000 时用 10000−t，否则用 t。寄存器 1 是湿度。两项再除 10 得 ℃ 和 %RH。详见[阶段 1](stage1.md)。上位机核对这两站的固定请求，成功响应还要核对内层 CRC 和换算值。变更设备表时同步修改解析和测试。

## 存储

仅 done=1 写 samples。主键 (session_id, seq)，received_at_utc 是电脑接收时间（UTC ISO 8601），另外保存 device_id、temp_x10、rh_x10、status、age_ms、result、raw。分别对时间及设备加时间建立索引。离线值是历史快照，分析环境数据时应筛选 status=1。CSV 不含 raw，数值保留十倍整数。

## 阶段 6 诊断

S4 行和 BOOT stage4 仍标记协议版本。阶段 6 另每约 5 秒上报 D6 行，校验规则与 S4 相同。新版上位机在报文页显示，不写入 samples。旧版会把 D6 计作坏行。识别阶段 6 需确认 D6 校验通过。

固定字段顺序为 D6、ms、stack_acq、stack_tx、stack_wd、peak、drop、txerr。每个字段用空格分隔，名称后接等号和无符号十进制数。ms 是板端毫秒时间。三项 stack 是采集、上报、看门狗任务自启动以来最小剩余栈，单位为 32 位字。peak 是上报队列历史最高占用条数，容量 8。drop 为队列满累计丢弃的新行数。txerr 为上报串口发送失败累计次数。
