namespace Gateway;

public sealed class Dashboard
{
    public readonly Dictionary<int, Sample> Latest = new();
    public readonly Dictionary<int, List<Sample>> History = new() { [1] = new(), [2] = new() };
    public readonly Dictionary<string,int> Errors = new();
    public readonly Queue<string> Logs = new();
    public int Saved, Duplicates, Invalid, FailedWrites, Resets;
    public bool Connected;
    public string Session = "";
    public string Link = "串口未连接";
    public string? Warning;
    public DateTime LastFrame;
    public int Revision;
    readonly Dictionary<int,uint> lastSeen = new();

    void ClearDevices()
    {
        Latest.Clear();
        lastSeen.Clear();
        LastFrame = default;
        foreach (var values in History.Values) values.Clear();
        Revision++;
    }

    public void Accept(Update u)
    {
        if (u.Connected is bool connected)
        {
            Connected = connected;
            Link = u.Message;
            ClearDevices();
        }
        if (u.Message.StartsWith("BOOT ")) ClearDevices();
        if (u.Message is "SESSION ERROR" or "CONFIG ERROR") Warning = u.Message;
        if (u.Invalid) { ++Invalid; Warning = u.Message; }
        if (u.Duplicate) ++Duplicates;
        if (u.Saved) ++Saved;
        if (u.Frame is Report r && !u.Duplicate)
        {
            if (Session != r.Session)
            {
                if (Session.Length > 0) ++Resets;
                Session = r.Session;
                ClearDevices();
            }
            LastFrame = u.Time;
            if (r.Done && !u.Saved) { ++FailedWrites; Warning = u.Message; }
            else if (FailedWrites == 0) Warning = null;
            if (!lastSeen.TryGetValue(r.Id, out uint seq) || seq < r.Seq)
            {
                lastSeen[r.Id] = r.Seq;
                if (r.Result != "OK")
                {
                    string key = r.Result == "EXCEPTION" ? $"EXCEPTION {r.Exception:X2}" : r.Result;
                    Errors[key] = Errors.GetValueOrDefault(key) + 1;
                }
                if (r.Done)
                {
                    var sample = r.At(u.Time);
                    Latest[r.Id] = sample;
                    var values = History[r.Id];
                    values.Add(sample);
                    if (values.Count > 240) values.RemoveAt(0);
                    Revision++;
                }
            }
        }
        Logs.Enqueue($"{DateTime.Now:HH:mm:ss.fff}  {u.Message}  {u.Raw}");
        while (Logs.Count > 500) Logs.Dequeue();
    }

    public static bool Join(Sample previous, Sample current) =>
        previous.State == 1 && current.State == 1 && previous.Session == current.Session &&
        previous.Id == current.Id && current.Utc >= previous.Utc &&
        (current.Utc - previous.Utc).TotalSeconds < 2;
}
