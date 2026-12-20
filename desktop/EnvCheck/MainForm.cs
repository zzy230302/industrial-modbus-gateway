using System.IO.Ports;
using System.Runtime.InteropServices;

namespace EnvCheck;

/// <summary>
/// 阶段 0 的环境验证窗口：显示运行时信息，列出本机串口。
/// 界面全部用代码创建（不用设计器），方便在文本里审阅。
/// </summary>
internal sealed class MainForm : Form
{
    private readonly TextBox _output;

    public MainForm()
    {
        Text = "EnvCheck - 阶段 0 环境验证";
        Width = 560;
        Height = 380;
        StartPosition = FormStartPosition.CenterScreen;

        var refreshButton = new Button
        {
            Text = "刷新串口列表",
            Dock = DockStyle.Top,
            Height = 36,
        };
        refreshButton.Click += (_, _) => ShowReport();

        _output = new TextBox
        {
            Multiline = true,
            ReadOnly = true,
            ScrollBars = ScrollBars.Vertical,
            Dock = DockStyle.Fill,
            Font = new Font(FontFamily.GenericMonospace, 10f),
        };

        // Dock 顺序：后加入的 Top 控件排在更上面，Fill 控件占满剩余空间
        Controls.Add(_output);
        Controls.Add(refreshButton);

        Load += (_, _) => ShowReport();
    }

    private void ShowReport()
    {
        var lines = new List<string>
        {
            $".NET 运行时 : {RuntimeInformation.FrameworkDescription}",
            $"操作系统    : {RuntimeInformation.OSDescription}",
            $"进程架构    : {RuntimeInformation.ProcessArchitecture}",
            $"检查时间    : {DateTime.Now:yyyy-MM-dd HH:mm:ss}",
            "",
            "本机串口：",
        };

        try
        {
            string[] ports = SerialPort.GetPortNames();
            Array.Sort(ports, StringComparer.OrdinalIgnoreCase);
            if (ports.Length == 0)
            {
                lines.Add("  （没有找到串口。插上开发板 USB_UART 或 USB 转 RS485 后点「刷新」）");
            }
            else
            {
                lines.AddRange(ports.Select(p => "  " + p));
            }
        }
        catch (Exception ex)
        {
            // 枚举串口读的是注册表，极少数情况下会因权限失败；显示出来而不是让程序崩溃
            lines.Add($"  枚举串口失败：{ex.GetType().Name}: {ex.Message}");
        }

        lines.Add("");
        lines.Add("看到这个窗口且上面信息正常 = WinForms 环境验证通过");

        _output.Text = string.Join(Environment.NewLine, lines);
    }
}
