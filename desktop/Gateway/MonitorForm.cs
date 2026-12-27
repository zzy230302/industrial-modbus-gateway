using System.IO.Ports;
using System.Collections.Concurrent;

namespace Gateway;

public sealed class MonitorForm : Form
{
    static readonly Color Ink = Color.FromArgb(26,48,67), Teal = Color.FromArgb(0,119,116),
                          Paper = Color.FromArgb(241,245,248);
    readonly Storage store;
    readonly Dashboard model = new();
    readonly ConcurrentQueue<Update> pending = new();
    readonly ComboBox ports = Box(100), filter = Box(118), device = Box(105);
    readonly Button toggle = Btn("连接", true);
    readonly Label link = TextLabel("串口未连接", 196), stats = TextLabel("", 800),
                   errors = TextLabel("", 880), info = TextLabel("", 850);
    readonly DataGridView live = Grid(), history = Grid();
    readonly TextBox raw = new() { ReadOnly=true, Multiline=true, ScrollBars=ScrollBars.Both,
        WordWrap=false, BackColor=Color.FromArgb(20,36,52), ForeColor=Color.FromArgb(212,234,241),
        Dock=DockStyle.Fill, Font=new Font("Consolas",10f), BorderStyle=BorderStyle.FixedSingle };
    readonly DateTimePicker from = Picker(DateTime.Now.AddHours(-1)), until = Picker(DateTime.Now.AddMinutes(1));
    readonly TabControl tabs = new() { Dock=DockStyle.Fill };
    readonly System.Windows.Forms.Timer timer = new() { Interval=250 };
    readonly Trend temp, humidity;
    CancellationTokenSource? cancel;
    Task? job;
    bool closing, busy;
    long lastPaint;
    bool dirtyLog;
    int lastRevision = -1;
    readonly CheckBox follow = new() { Checked=true, Text="自动滚动", AutoSize=true,Margin=new Padding(6,8,0,0) };

    static ComboBox Box(int width) => new() { DropDownStyle=ComboBoxStyle.DropDownList, Width=width, Margin=new Padding(4,5,6,0) };
    static Label TextLabel(string text,int width) => new() { Text=text,Width=width,Height=35,
        TextAlign=ContentAlignment.MiddleLeft,AutoEllipsis=true,Margin=new Padding(4,1,3,0) };
    static Button Btn(string text,bool accent=false)
    {
        var b = new Button { Text=text,Size=new Size(86,32),FlatStyle=FlatStyle.Flat,
            BackColor=accent ? Teal : Color.White, ForeColor=accent ? Color.White : Ink,
            Margin=new Padding(4,2,5,0),Cursor=Cursors.Hand };
        b.FlatAppearance.BorderColor=accent ? Teal : Color.FromArgb(198,211,222);
        return b;
    }
    static DateTimePicker Picker(DateTime t) => new() { Format=DateTimePickerFormat.Custom,
        CustomFormat="yyyy-MM-dd HH:mm:ss",Value=t,Width=230,Margin=new Padding(2,5,4,0) };
    static FlowLayoutPanel Bar(params Control[] children)
    {
        var p=new FlowLayoutPanel { Dock=DockStyle.Fill,WrapContents=false,Margin=Padding.Empty };
        p.Controls.AddRange(children);
        return p;
    }
    static TableLayoutPanel Stack(params int[] sizes)
    {
        var p=new TableLayoutPanel { Dock=DockStyle.Fill,ColumnCount=1,RowCount=sizes.Length,Margin=Padding.Empty };
        p.ColumnStyles.Add(new ColumnStyle(SizeType.Percent,100));
        foreach (int size in sizes) p.RowStyles.Add(size==0 ? new RowStyle(SizeType.Percent,100)
                                                         : new RowStyle(SizeType.Absolute,size));
        return p;
    }
    static DataGridView Grid() => new()
    {
        Dock=DockStyle.Fill, ReadOnly=true, AllowUserToAddRows=false, AllowUserToDeleteRows=false,
        AllowUserToResizeRows=false, RowHeadersVisible=false, AutoSizeColumnsMode=DataGridViewAutoSizeColumnsMode.Fill,
        BackgroundColor=Color.White, BorderStyle=BorderStyle.None, CellBorderStyle=DataGridViewCellBorderStyle.SingleHorizontal,
        ColumnHeadersHeight=34, RowTemplate={ Height=34 }, GridColor=Color.FromArgb(225,232,237),
        ColumnHeadersDefaultCellStyle=new(){ BackColor=Color.FromArgb(224,234,239), ForeColor=Ink, Padding=new Padding(6,0,0,0) },
        DefaultCellStyle=new(){ ForeColor=Ink, Padding=new Padding(6,0,0,0), SelectionBackColor=Color.FromArgb(221,243,240),
            SelectionForeColor=Ink }, EnableHeadersVisualStyles=false, SelectionMode=DataGridViewSelectionMode.FullRowSelect,
        MultiSelect=false, Margin=Padding.Empty
    };

    public MonitorForm(Storage db)
    {
        store=db;
        Text="工业设备数据采集终端  ·  Modbus RTU";
        Font=new Font("Microsoft YaHei UI",10);
        AutoScaleMode=AutoScaleMode.Dpi;
        AutoScaleDimensions=new SizeF(96,96);
        StartPosition=FormStartPosition.CenterScreen;
        ClientSize=new Size(1120,760);
        MinimumSize=new Size(1080,690);
        BackColor=Paper; ForeColor=Ink;
        var root=Stack(66,0,40);
        Controls.Add(root);
        var header=Bar();
        header.BackColor=Ink; header.Padding=new Padding(14,14,0,0);
        var title=TextLabel("温湿度采集终端",218);
        title.Font=new Font(Font.FontFamily,16,FontStyle.Bold);
        var speed=TextLabel("115200  ·  8N1",155);
        title.ForeColor=speed.ForeColor=link.ForeColor=Color.White;
        var refresh=Btn("刷新");
        header.Controls.AddRange([title,ports,refresh,speed,toggle,link]);
        root.Controls.Add(header,0,0);
        tabs.Margin=new Padding(14,12,14,0);
        tabs.ItemSize=new Size(140,36);
        tabs.SizeMode=TabSizeMode.Fixed;
        root.Controls.Add(tabs,0,1);
        stats.Dock=DockStyle.Fill; stats.Padding=new Padding(12,0,0,0);
        root.Controls.Add(stats,0,2);
        void Page(string name, Control layout)
        {
            var page=new TabPage(name) { BackColor=Paper, Padding=new Padding(10,8,10,6) };
            page.Controls.Add(layout);
            tabs.TabPages.Add(page);
        }
        foreach (var c in new[]{"设备","状态","温度 °C","湿度 %RH","数据年龄","最后上报","本轮结果"})
        {
            int i=live.Columns.Add(c,c);
            live.Columns[i].SortMode=DataGridViewColumnSortMode.NotSortable;
        }
        live.Rows.Add(2);
        live.Columns[0].FillWeight=135;
        temp=new Trend(model,true); humidity=new Trend(model,false);
        var panel=Stack(108,40,0,0);
        panel.Controls.Add(live,0,0);
        foreach(var box in new[]{filter,device})
        {
            box.Items.AddRange(["全部设备","站 1","站 2"]);
            box.SelectedIndex=0;
        }
        panel.Controls.Add(Bar(TextLabel("实时趋势",80),device,TextLabel("最近 120 秒    ·    异常和离线时曲线留空，表格保留上次有效值",560)),0,1);
        panel.Controls.Add(temp,0,2);
        panel.Controls.Add(humidity,0,3);
        Page("实时监测",panel);
        var trace=Stack(42,0);
        errors.Dock=DockStyle.Fill;
        var traceTop=Stack(40);
        traceTop.Controls.Add(errors);
        var traceHead=new Panel { Dock=DockStyle.Fill };
        follow.Dock=DockStyle.Right;
        traceHead.Controls.Add(traceTop); traceHead.Controls.Add(follow);
        trace.Controls.Add(traceHead,0,0); trace.Controls.Add(raw,0,1);
        Page("报文与错误",trace);

        var query=Btn("查询",true); var export=Btn("导出 CSV"); var recent=Btn("近1小时");
        recent.Width=108; export.Width=110;
        var archive=Stack(44,36,0);
        archive.Controls.Add(Bar(filter,from,TextLabel("至",24),until,recent,query,export),0,0);
        info.Dock=DockStyle.Fill; info.Text="按本地时间查询，包含起始时间，不含结束时间。";
        archive.Controls.Add(info,0,1);
        archive.Controls.Add(history,0,2);
        Page("历史记录",archive);

        device.SelectedIndexChanged+=(_,_)=>{ temp.Device=humidity.Device=device.SelectedIndex; PaintCharts(); };
        recent.Click+=async (_,_)=> { from.Value=DateTime.Now.AddHours(-1); until.Value=DateTime.Now.AddSeconds(1); await Search(false); };
        query.Click+=async (_,_)=>await Search(false);
        export.Click+=async (_,_)=>await Search(true);
        refresh.Click+=(_,_)=>RefreshPorts();
        toggle.Click+=async (_,_)=>await Toggle();
        tabs.SelectedIndexChanged+=(_,_)=>{ dirtyLog=true; PaintCharts(); };
        timer.Tick+=(_,_)=>Render();
        Shown+=(_,_)=>{ RefreshPorts(); Render(); timer.Start(); };
        FormClosing+=async (_,e)=>
        {
            if (job==null) return;
            e.Cancel=true;
            if (closing) return;
            closing=true; toggle.Enabled=false;
            await Stop();
            Close();
        };
        FormClosed+=(_,_)=>timer.Dispose();
    }

    void RefreshPorts()
    {
        if (job!=null) return;
        string selected=ports.Text;
        ports.Items.Clear();
        ports.Items.AddRange(SerialPort.GetPortNames().Order().ToArray());
        if (ports.Items.Contains(selected)) ports.SelectedItem=selected;
        else if (ports.Items.Count>0) ports.SelectedIndex=0;
    }

    async Task Toggle()
    {
        if (job is not null)
        {
            toggle.Enabled=false;
            await Stop();
            toggle.Enabled=true;
            return;
        }
        string name=ports.Text;
        if (name=="") { link.Text="未发现串口，请刷新"; return; }
        cancel=new();
        var token=cancel.Token;
        var service=new SerialService(store,u=>{
            if (u.Invalid && pending.Count>=512) return;
            pending.Enqueue(u);
        });
        ports.Enabled=false; toggle.Text="断开";
        job=Task.Run(()=>service.Run(name,token));
    }

    async Task Stop()
    {
        cancel?.Cancel();
        if (job!=null) await job;
        cancel?.Dispose(); cancel=null; job=null;
        ports.Enabled=true; toggle.Text="连接";
        Render();
    }

    void PaintCharts() { temp.Invalidate(); humidity.Invalidate(); }

    void Render()
    {
        for (int i=0; i<512 && pending.TryDequeue(out var item); i++)
        {
            model.Accept(item);
            dirtyLog=true;
        }
        bool stale=model.Connected && (DateTime.UtcNow-model.LastFrame).TotalSeconds>4;
        link.Text=model.Connected ? ports.Text+(stale ? " · 等待数据" : " · 通信正常") :
                  job==null ? "串口未连接" : "串口断开 · 重连中";
        link.ForeColor=model.Connected && !stale ? Color.Aquamarine : Color.White;
        for (int i=1;i<=2;i++)
        {
            var row=live.Rows[i-1];
            bool found=model.Latest.TryGetValue(i,out var x);
            bool missing=found && (DateTime.UtcNow-x!.Utc).TotalSeconds>4;
            string state=!model.Connected ? "未连接" : !found || stale || missing ? "等待数据" : x!.Status;
            string age=x?.Age is uint ms ? $"{ms/1000d+Math.Max(0,(DateTime.UtcNow-x.Utc).TotalSeconds):F1} 秒" : "—";
            row.SetValues(i==1?"01   温湿度变送器":"02   模拟从站",state,x?.Temperature??"—",x?.Humidity??"—",
                          age,x?.Utc.ToLocalTime().ToString("HH:mm:ss")??"—",x?.Result??"—");
            row.Cells[1].Style.ForeColor=state=="正常"?Teal:state is "异常" or "离线"?Color.Firebrick:Color.SlateGray;
        }
        live.ClearSelection();
        stats.Text=$"本次入库 {model.Saved}    重复 {model.Duplicates}    坏行 {model.Invalid}    设备错误 {model.Errors.Values.Sum()}    写入失败 {model.FailedWrites}    会话切换 {model.Resets}    {model.Warning ?? model.Session}";
        errors.Text="最近 500 条   ·   "+(model.Errors.Count==0 ? "尚无设备错误" :
            string.Join("    ",model.Errors.Select(x=>$"{x.Key}  {x.Value}")));
        if (tabs.SelectedIndex==1 && dirtyLog && (follow.Checked || raw.TextLength==0))
        {
            raw.Lines=model.Logs.ToArray();
            raw.SelectionStart=raw.TextLength; raw.ScrollToCaret(); dirtyLog=false;
        }
        if (model.Revision!=lastRevision || Environment.TickCount64-lastPaint>1000)
        {
            PaintCharts(); lastPaint=Environment.TickCount64; lastRevision=model.Revision;
        }
    }

    async Task Search(bool csv)
    {
        if (busy) return;
        busy=true;
        try
        {
            DateTime Local(DateTimePicker picker) => DateTime.SpecifyKind(
                picker.Value.AddTicks(-(picker.Value.Ticks%TimeSpan.TicksPerSecond)), DateTimeKind.Local);
            var start=Local(from); var end=Local(until); int id=filter.SelectedIndex;
            if (start>=end) throw new ArgumentException("起始时间必须早于结束时间");
            if (csv)
            {
                using var dialog=new SaveFileDialog { Filter="CSV 文件|*.csv", FileName=$"samples-{DateTime.Now:yyyyMMdd-HHmmss}.csv" };
                if (dialog.ShowDialog(this)!=DialogResult.OK) return;
                string path=dialog.FileName;
                if (!path.EndsWith(".csv",StringComparison.OrdinalIgnoreCase)) throw new ArgumentException("请选择 .csv 文件");
                int n=await Task.Run(()=>store.Export(path,start,end,id));
                info.Text=$"已导出 {n} 条记录至 {path}";
            }
            else
            {
                var data=await Task.Run(()=>store.Query(start,end,id,1001).ToList());
                history.DataSource=data.Take(1000).Select(s=>new {
                    本地时间=s.Utc.ToLocalTime().ToString("yyyy-MM-dd HH:mm:ss.fff"),站号=s.Id,
                    温度=s.Temperature,湿度=s.Humidity,状态=s.Status,年龄ms=s.Age,结果=s.Result,序号=s.Seq,会话=s.Session
                }).ToList();
                history.Columns[0].FillWeight=255;
                history.Columns[8].FillWeight=255;
                history.Columns[6].FillWeight=155;
                history.Columns[1].FillWeight=75;
                history.Columns[7].FillWeight=85;
                info.Text=data.Count>1000 ? "显示最近 1000 条，导出包含所选范围的全部记录。" : $"共 {data.Count} 条   ·   温度 °C    湿度 %RH";
            }
        }
        catch(Exception e) { info.Text="操作失败："+e.Message; }
        finally { busy=false; }
    }
}
