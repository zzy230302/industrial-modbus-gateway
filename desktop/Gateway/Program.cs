namespace Gateway;

internal static class Program
{
    [STAThread]
    static void Main()
    {
        ApplicationConfiguration.Initialize();
        string folder = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                     "ModbusGateway");
        try { Application.Run(new MonitorForm(new Storage(Path.Combine(folder, "samples.db")))); }
        catch (Exception ex) { MessageBox.Show(ex.Message, "采集终端启动失败"); }
    }
}
