using Gateway;
using System.Reflection;
using System.Text;

partial class Checks
{
    static void Software()
    {
        ApplicationConfiguration.Initialize();
        string dir=Path.Combine("build","checks-"+Guid.NewGuid().ToString("N"));
        string path=Path.Combine(dir,"check.db"), csv=Path.Combine(dir,"samples.csv");
        var db=new Storage(path);
        var m=new Dashboard();
        var receiver=new Receiver(db,m.Accept);
        string[] lines=File.ReadAllLines("tests/stage4/sample.txt");
        string a=lines[2], b=lines[3];
        void Feed(string s) => receiver.Feed(Encoding.ASCII.GetBytes(s+"\r\n"));
        string Sign(string s) => s[..^5]+"*"+Protocol.Crc(Encoding.ASCII.GetBytes(s[..^5])).ToString("X4");
        m.Accept(new("open",Connected:true));
        var diag=Sign("D6 ms=5000 stack_acq=300 stack_tx=256 stack_wd=200 peak=1 drop=0 txerr=0*0000");
        Feed(diag);
        Require(m.Saved==0 && m.Invalid==0 && !Protocol.Diagnostic(diag.Replace("5000","5001")),
                "RTOS diagnostic CRC and isolation");
        Feed(lines[0]);
        Require(m.Saved==0 && m.Errors["TIMEOUT"]==1,"retry excluded");
        Feed(lines[1]);
        Require(m.Connected && m.Latest[1] is {State:3,Temp:null,Rh:null,Age:null},"offline, port open");
        RenderCheck(db,m,"offline","离线");
        Feed("bad");
        Feed(a.Replace("179","178"));
        Feed(Sign(a.Replace("id=1","id=3")));
        Feed(Sign(a.Replace("seq=630","seq=4294967296")));
        Feed(Sign(a.Replace("CB8D","CB8")));
        Feed(Sign(a.Replace("CB8D","CB80")));
        Feed(new string('x',100000)+a);
        Require(m.Invalid==7 && m.Saved==1,"bad CRC, fields, overflow, odd hex, inner CRC, oversized");
        foreach(byte x in Encoding.ASCII.GetBytes(a+"\r\n")) receiver.Feed(new byte[]{x});
        Feed(b+"\n"+a+"\r\n"+b);
        Require(m.Saved==3 && m.Duplicates==2 && m.Latest[1].Temp==179 && m.Latest[2].Rh==550,"split + sticky + duplicates");
        var history=m.History[1];
        Require(!Dashboard.Join(history[0],history[1]) &&
            !Dashboard.Join(history[1],history[1] with {Utc=history[1].Utc.AddSeconds(2)}) &&
            Dashboard.Join(history[1],history[1] with {Utc=history[1].Utc.AddSeconds(1)}),"trend gaps");
        RenderCheck(db,m,"both","正常");
        new Receiver(new Storage(path),m.Accept).Feed(Encoding.ASCII.GetBytes(a+"\n"));
        Feed(Sign(a.Replace("D57AA0CB372C55BB","1234567890ABCDEF")));
        Require(m.Saved==4 && m.Resets==1 && m.Duplicates==3,"reopen + new session");
        var from=DateTime.UtcNow.AddDays(-1);
        var end=DateTime.UtcNow.AddDays(1);
        Require(db.Query(from,end,0).Count()==4 && db.Query(from,end,2).Single().Raw==b &&
                !db.Query(from,history.Last().Utc,0).Any(x=>x.Session==m.Session),"history + time + id");
        Require(db.Export(csv,from,end,1)==3 && File.ReadAllLines(csv).Length==4 &&
                File.ReadAllLines(csv).Last().EndsWith(",1,,,3,,TIMEOUT"),"CSV");
        for(int i=0;i<600;i++) Feed("?");
        m.Accept(new("closed",Connected:false));
        Require(m.Logs.Count==500 && !m.Connected && m.Latest.Count==0,"bounded log + disconnect");
        RenderCheck(db,m,"closed","未连接");
    }

    static void RenderCheck(Storage db,Dashboard data,string name,string expected)
    {
        using var form=new MonitorForm(db){Opacity=0,ShowInTaskbar=false};
        const BindingFlags flags=BindingFlags.NonPublic|BindingFlags.Instance;
        T Field<T>(string key) => (T)typeof(MonitorForm).GetField(key,flags)!.GetValue(form)!;
        var model=Field<Dashboard>("model");
        model.Accept(new("test",Connected:data.Connected));
        foreach(var s in data.Latest.Values)
            model.Accept(new(s.Result,Protocol.Parse(s.Raw),DateTime.UtcNow,true,Raw:s.Raw));
        form.Show();
        Application.DoEvents();
        Require((string)Field<DataGridView>("live")[1,0].Value==expected,"UI "+name);
        if (name=="both")
        {
            for(int i=0;i<3;i++)
            {
                Field<TabControl>("tabs").SelectedIndex=i;
                if(i==2)
                {
                    var task=(Task)typeof(MonitorForm).GetMethod("Search",flags)!.Invoke(form,[false])!;
                    while(!task.IsCompleted) { Application.DoEvents(); Thread.Sleep(10); }
                    Require(Field<DataGridView>("history").Rows.Count==3,"history grid");
                }
                typeof(MonitorForm).GetMethod("Render",flags)!.Invoke(form,null);
                Application.DoEvents();
                using var image=new Bitmap(form.Width,form.Height);
                form.DrawToBitmap(image,new Rectangle(Point.Empty,form.Size));
                image.Save($"build/preview{i}.png");
            }
        }
        form.Close();
    }
}
