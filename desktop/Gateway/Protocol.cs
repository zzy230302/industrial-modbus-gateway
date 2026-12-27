using System.Globalization;
using System.Text;

namespace Gateway;

public record Sample(string Session, uint Seq, DateTime Utc, int Id, int? Temp, int? Rh,
    int State, uint? Age, string Result, string Raw)
{
    public string Status => State switch { 1 => "正常", 2 => "异常", 3 => "离线", _ => "未知" };
    public string Temperature => Temp.HasValue ? $"{Temp / 10.0:F1}" : "—";
    public string Humidity => Rh.HasValue ? $"{Rh / 10.0:F1}" : "—";
}

public record Report(string Session, uint Seq, uint Tick, int Id, int Attempt, bool Done,
    string Result, byte Exception, int State, uint Fail, int? Temp, int? Rh, uint? Age,
    uint Cost, string Tx, string Rx, string Raw)
{
    public Sample At(DateTime utc) => new(Session, Seq, utc, Id, Temp, Rh, State, Age, Result, Raw);
}

public static class Protocol
{
    static readonly string[] Keys = "seq ms id try done result ex state fail valid temp rh age cost max errors tx rx".Split();
    public static ushort Crc(ReadOnlySpan<byte> data)
    {
        ushort crc = 65535;
        foreach (byte b in data)
        {
            crc ^= b;
            for (int i = 0; i < 8; i++)
                crc = (ushort)((crc >> 1) ^ ((crc & 1) == 0 ? 0 : 0xA001));
        }
        return crc;
    }

    static void Check(bool ok) { if (!ok) throw new FormatException("字段不合法"); }
    static uint U(string value) => uint.Parse(value, NumberStyles.None, CultureInfo.InvariantCulture);
    static int I(string value) => int.Parse(value, NumberStyles.AllowLeadingSign, CultureInfo.InvariantCulture);
    public static bool Diagnostic(string raw)
    {
        if (!raw.StartsWith("D6 ", StringComparison.Ordinal) || raw.Length < 6 ||
            raw[^5]!='*' || raw[^4..]!=Crc(Encoding.ASCII.GetBytes(raw[..^5])).ToString("X4"))
            return false;
        var fields=raw[3..^5].Split(' ');
        string[] keys=["ms=","stack_acq=","stack_tx=","stack_wd=","peak=","drop=","txerr="];
        return fields.Length==keys.Length && fields.Select((f,i)=>
            f.StartsWith(keys[i],StringComparison.Ordinal) &&
            uint.TryParse(f[keys[i].Length..], NumberStyles.None,CultureInfo.InvariantCulture,out _)).All(x=>x);
    }

    public static Report Parse(string raw)
    {
        Check(raw.Length is > 25 and <= 960 && raw[^5] == '*' && raw.All(c => c is >= ' ' and <= '~'));
        string body = raw[..^5];
        if (raw[^4..] != Crc(Encoding.ASCII.GetBytes(body)).ToString("X4"))
            throw new FormatException("行 CRC 错误");
        var parts = body.Split(' ');
        Check(parts.Length == Keys.Length + 2 && parts[0] == "S4" &&
              parts[1].Length == 16 && parts[1].All(char.IsAsciiHexDigitUpper));
        var v = new string[Keys.Length];
        for (int i = 0; i < Keys.Length; ++i)
        {
            string prefix = Keys[i] + "=";
            Check(parts[i + 2].StartsWith(prefix, StringComparison.Ordinal));
            v[i] = parts[i + 2][prefix.Length..];
        }
        uint seq = U(v[0]), tick = U(v[1]), fail = U(v[8]), age = U(v[12]), cost = U(v[13]);
        int id = I(v[2]), attempt = I(v[3]), state = I(v[7]), temp = I(v[10]), rh = I(v[11]);
        _ = U(v[14]); _ = U(v[15]);
        Check(seq > 0 && id is 1 or 2 && attempt is 1 or 2 && state is >= 0 and <= 3 &&
              v[4] is "0" or "1" && v[9] is "0" or "1" && v[6].Length == 2 &&
              temp is >= -55535 and <= 9999 && rh is >= 0 and <= 65535);
        byte ex = byte.Parse(v[6], NumberStyles.AllowHexSpecifier, CultureInfo.InvariantCulture);
        bool done = v[4] == "1", valid = v[9] == "1";
        string result = v[5];
        Check(result is "OK" or "CRC" or "TRUNCATED" or "TIMEOUT" or "EXCEPTION" or
              "FRAME" or "TX" or "UART" or "OVERFLOW" or "DEADLINE");
        Check(v[16] == (id == 1 ? "01040000000271CB" : "02040000000271F8") &&
              v[17].Length <= 512 && v[17].All(char.IsAsciiHexDigitUpper));
        byte[] rx = Convert.FromHexString(v[17]);
        Check(done == (result == "OK" || attempt == 2));
        Check(valid || (age == uint.MaxValue && temp == 0 && rh == 0 && state != 1));
        Check(result == "EXCEPTION" || ex == 0);
        if (result == "OK")
        {
            Check(valid && state == 1 && age == 0 && fail == 0 && rx.Length == 9 &&
                  rx[0] == id && rx[1] == 4 && rx[2] == 4 && Crc(rx) == 0);
            int t = rx[3] * 256 + rx[4];
            Check(temp == (t >= 10000 ? 10000 - t : t) && rh == rx[5] * 256 + rx[6]);
        }
        else
        {
            if (done) Check(state is 2 or 3 && fail > 0);
            if (result == "TIMEOUT") Check(rx.Length == 0);
            if (result == "EXCEPTION") Check(rx.Length == 5 && rx[0] == id && rx[1] == 132 &&
                                             rx[2] == ex && Crc(rx) == 0);
        }
        return new(parts[1], seq, tick, id, attempt, done, result, ex, state, fail,
                   valid ? temp : null, valid ? rh : null, valid ? age : null, cost, v[16], v[17], raw);
    }
}

public sealed class Framer
{
    readonly byte[] buffer = new byte[961];
    int used;
    bool discard;

    public void Feed(ReadOnlySpan<byte> data, Action<string> receive, Action<string> bad)
    {
        foreach (byte b in data)
        {
            if (b == 10)
            {
                if (discard) bad("超长行");
                else
                {
                    if (used > 0 && buffer[used-1] == 13) used--;
                    if (used > 960) bad("超长行");
                    else if (used > 0) receive(Encoding.ASCII.GetString(buffer, 0, used));
                }
                used = 0;
                discard = false;
            }
            else if (used < buffer.Length) buffer[used++] = b;
            else discard = true;
        }
    }
}
