using System.Drawing.Drawing2D;
using System.Drawing.Text;

namespace Gateway;

public sealed class Trend : Control
{
    public Dashboard Model { get; }
    public bool Temperature { get; }
    public int Device { get; set; }
    public float ScaleFactor => DeviceDpi / 96f;
    public Trend(Dashboard model, bool temperature)
    {
        Model = model;
        Temperature = temperature;
        DoubleBuffered = true;
        ResizeRedraw = true;
        BackColor = Color.White;
        Dock = DockStyle.Fill;
        Margin = new Padding(0,5,0,5);
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        Graphics g = e.Graphics;
        g.SmoothingMode = SmoothingMode.AntiAlias;
        g.TextRenderingHint = TextRenderingHint.ClearTypeGridFit;
        float s = ScaleFactor;
        int px(int n) => (int)(s*n);
        using var bold = new Font(Font, FontStyle.Bold);
        using var ink = new SolidBrush(Color.FromArgb(26,48,67));
        using var muted = new SolidBrush(Color.FromArgb(96,116,133));
        using var grid = new Pen(Color.FromArgb(229,236,240));
        var rect = Rectangle.FromLTRB(px(68),px(44),Width-px(38),Height-px(27));
        if (rect.Height < 30 || rect.Width < 200) return;
        g.DrawString(Temperature ? "温度   °C" : "相对湿度   %RH", bold, ink, px(14), px(9));
        var now = DateTime.UtcNow;
        var since = now.AddSeconds(-120);
        double Value(Sample x) => (Temperature ? x.Temp : x.Rh)!.Value / 10d;
        var lines = Model.History.Where(p => Device == 0 || p.Key == Device)
            .Select(p => (Id:p.Key, Samples:p.Value.Where(x => x.Utc >= since).ToList())).ToArray();
        var points = lines.SelectMany(x => x.Samples).Where(x => x.State == 1).Select(Value).ToArray();
        double min = Math.Floor(points.DefaultIfEmpty(0).Min()-0.5);
        double max = Math.Max(min+2, Math.Ceiling(points.DefaultIfEmpty(1).Max()+0.5));
        float X(DateTime t) => rect.Left + (float)((t-since).TotalSeconds/120)*rect.Width;
        float Y(double val) => rect.Bottom - (float)((val-min)/(max-min))*rect.Height;
        int rows = rect.Height < px(100) ? 2 : 4;
        for (int i=0; i<=rows; ++i)
        {
            double v = min+(max-min)*i/rows;
            g.DrawLine(grid,rect.Left,Y(v),rect.Right,Y(v));
            var label = v.ToString("0.##");
            g.DrawString(label,Font,muted,rect.Left-px(9)-g.MeasureString(label,Font).Width,Y(v)-Font.Height/2);
        }
        for (int i=0;i<=4;++i)
        {
            DateTime t = since.AddSeconds(i*30);
            g.DrawString(t.ToLocalTime().ToString("HH:mm:ss"),Font,muted,X(t)-px(27),rect.Bottom+px(4));
        }
        foreach (var row in lines)
        {
            Color color = row.Id == 1 ? Color.FromArgb(0,126,127) : Color.FromArgb(194,93,19);
            using var pen = new Pen(color,2*s);
            using var brush = new SolidBrush(color);
            int left = rect.Right-px(row.Id == 1 ? 175 : 75);
            g.DrawLine(pen,left,px(20),left+px(21),px(20));
            g.DrawString($"站 {row.Id}", Font,ink,left+px(26),px(10));
            Sample? prev = null;
            foreach (var x in row.Samples)
            {
                if (x.State != 1) { prev = null; continue; }
                var point = new PointF(X(x.Utc),Y(Value(x)));
                if (prev != null && Dashboard.Join(prev,x))
                    g.DrawLine(pen,new PointF(X(prev.Utc),Y(Value(prev))),point);
                else g.FillEllipse(brush,point.X-2*s,point.Y-2*s,4*s,4*s);
                prev = x;
            }
            if (prev != null)
                g.FillEllipse(brush,X(prev.Utc)-3*s,Y(Value(prev))-3*s,6*s,6*s);
        }
        if (points.Length == 0)
            g.DrawString("最近两分钟暂无有效读数",Font,muted,rect.Left+rect.Width/2-px(77),rect.Top+rect.Height/2-px(10));
    }
}
