using System.IO.Ports;
using Microsoft.Data.Sqlite;

namespace Gateway;

public record Update(string Message, Report? Frame = null, DateTime Time = default,
                     bool Saved = false, bool Duplicate = false, bool Invalid = false,
                     bool? Connected = null, string? Raw = null);

public sealed class Receiver(Storage store, Action<Update> post)
{
    readonly Framer framer = new();

    public void Feed(ReadOnlySpan<byte> bytes) =>
        framer.Feed(bytes, Receive, msg => post(new(msg, Invalid: true)));

    void Receive(string line)
    {
        if (line is "BOOT stage4" or "BOOT stage4 IWDG" or "SESSION ERROR" or "CONFIG ERROR" or
            "NET7 169.254.75.30:502" or "NET7 INIT ERROR")
        {
            post(new(line, Raw: line));
            return;
        }
        if (Protocol.Diagnostic(line))
        {
            post(new("RTOS 诊断", Raw: line));
            return;
        }
        Report report;
        try { report = Protocol.Parse(line); }
        catch (Exception e) when (e is FormatException or OverflowException)
        {
            post(new(line.StartsWith("S3 ") ? "请烧录阶段 4 固件" : e.Message, Invalid: true, Raw: line));
            return;
        }
        var utc = DateTime.UtcNow;
        bool saved = false;
        if (report.Done)
        {
            try { saved = store.Insert(report.At(utc)); }
            catch (Exception e) when (e is SqliteException or IOException or UnauthorizedAccessException)
            {
                post(new("入库失败：" + e.Message, report, utc, Raw: line));
                return;
            }
            if (!saved) { post(new("重复帧", report, utc, Duplicate: true, Raw: line)); return; }
        }
        post(new(report.Result, report, utc, Saved: saved, Raw: line));
    }
}

public sealed class SerialService(Storage storage, Action<Update> post)
{
    public async Task Run(string name, CancellationToken token)
    {
        var bytes = new byte[2048];
        while (!token.IsCancellationRequested)
        {
            try
            {
                var reader = new Receiver(storage, post);
                using var port = new SerialPort(name, 115200, Parity.None, 8, StopBits.One)
                    { DtrEnable = false, RtsEnable = false, ReadTimeout = 250 };
                port.Open();
                post(new(name + " 已打开", Connected: true));
                long last = Environment.TickCount64;
                while (!token.IsCancellationRequested)
                {
                    try
                    {
                        int n = port.Read(bytes, 0, bytes.Length);
                        if (n == 0) throw new IOException("串口已关闭");
                        last = Environment.TickCount64;
                        reader.Feed(bytes.AsSpan(0, n));
                    }
                    catch (TimeoutException)
                    {
                        if (Environment.TickCount64 - last > 5000)
                            throw new IOException("5 秒未收到数据");
                    }
                }
            }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException or
                   InvalidOperationException or ArgumentException or System.ComponentModel.Win32Exception)
            {
                if (token.IsCancellationRequested) break;
                post(new($"{name} 断开，2 秒后重连 · {e.Message}", Connected: false));
                try { await Task.Delay(2000, token).ConfigureAwait(false); }
                catch (OperationCanceledException) { break; }
            }
        }
        post(new("串口已关闭", Connected: false));
    }
}
