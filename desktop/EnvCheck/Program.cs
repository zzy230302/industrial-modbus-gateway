namespace EnvCheck;

internal static class Program
{
    [STAThread]
    private static void Main()
    {
        // .NET 6+ 的 WinForms 模板方法：统一设置高 DPI、默认字体、视觉样式
        ApplicationConfiguration.Initialize();
        Application.Run(new MainForm());
    }
}
