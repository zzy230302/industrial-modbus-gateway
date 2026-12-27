using Gateway;
using System.Collections.Concurrent;
using System.Text;

partial class Checks
{
    static void Require(bool ok, string name)
    {
        if (!ok) throw new Exception(name);
        Console.WriteLine("PASS " + name);
    }

    [STAThread]
    static void Main(string[] args)
    {
        if (args.Length == 0) { Software(); return; }
        if (args[0]=="ui") { Live(args[1]); return; }
        bool retry = args[0]=="retry";
        bool resets = args[0] == "resets";
        using var log = new StreamWriter(args[0]+".txt") { AutoFlush=true };
        var db = new Storage("check.db");
        var seen = new HashSet<string>();
        void Record(string s)
        {
            log.WriteLine($"{DateTime.UtcNow:O} {s}");
            if (!s.StartsWith("S4 ")) Console.WriteLine(s);
        }
        for (int i=1;i<=(resets||retry?1:10);i++)
        {
            using var stop = new CancellationTokenSource();
            using var queue = new BlockingCollection<Update>();
            using var blocker = new System.IO.Ports.SerialPort(args[1],115200);
            if (retry) blocker.Open();
            var task = Task.Run(()=>new SerialService(db,queue.Add).Run(args[1],stop.Token));
            long deadline=Environment.TickCount64+(resets?360000:12000);
            bool passed=false;
            string current="";
            int mask=0;
            bool boot=false;
            try
            {
                while (Environment.TickCount64<deadline && !passed)
                {
                    if (!queue.TryTake(out var u,500)) continue;
                    Record(u.Raw ?? u.Message);
                    if (retry && u.Connected==false && blocker.IsOpen) blocker.Close();
                    // RESET can interrupt a line before CRLF. Keep the broken
                    // fragment invalid, but retain the trailing boot marker.
                    if (u.Message.StartsWith("BOOT ") ||
                        (u.Invalid && u.Raw?.EndsWith("BOOT stage4",StringComparison.Ordinal)==true))
                        boot=true;
                    if (u.Frame is not Report r || !u.Saved || r.Result!="OK") continue;
                    if (r.Session!=current) { current=r.Session; mask=0; }
                    mask|=1<<r.Id;
                    if (mask!=6) continue;
                    if (!resets) { Record($"CYCLE {i} {current} BOTH_OK"); passed=true; }
                    else if (!seen.Contains(current) && (seen.Count==0 || boot))
                    {
                        Record($"RESET {seen.Count} {current} BOTH_OK");
                        seen.Add(current);
                        boot=false;
                        passed=seen.Count==11;
                    }
                }
            }
            finally
            {
                stop.Cancel();
                task.GetAwaiter().GetResult();
                foreach(var item in queue) Record(item.Raw ?? item.Message);
            }
            Require(passed && !blocker.IsOpen,"serial "+i);
        }
        Record("PASS "+args[0]);
    }


}
