using Gateway;
using System.Reflection;

partial class Checks
{
    static void Live(string port)
    {
        ApplicationConfiguration.Initialize();
        using var log=new StreamWriter("ui.txt"){AutoFlush=true};
        using var form=new MonitorForm(new Storage("ui.db")){Opacity=0,ShowInTaskbar=false};
        T Field<T>(string key) => (T)typeof(MonitorForm).GetField(key,
            BindingFlags.NonPublic|BindingFlags.Instance)!.GetValue(form)!;
        form.Show();
        Application.DoEvents();
        var combo=Field<ComboBox>("ports");
        combo.SelectedItem=port;
        Require(combo.Text==port,"board port");
        var rows=Field<DataGridView>("live");
        var model=Field<Dashboard>("model");
        var button=Field<Button>("toggle");
        void WaitFor(string first,string second,bool connected)
        {
            var start=Environment.TickCount64;
            do
            {
                Application.DoEvents();
                if (model.Connected==connected && (string)rows[1,0].Value==first &&
                    (string)rows[1,1].Value==second && button.Enabled)
                {
                    log.WriteLine($"{DateTime.UtcNow:O} {Field<Label>("link").Text} A={first} B={second} saved={model.Saved}");
                    Require(model.FailedWrites==0,first+" / "+second);
                    return;
                }
                Thread.Sleep(20);
            } while(Environment.TickCount64-start<15000);
            throw new TimeoutException(first+" / "+second);
        }
        button.PerformClick();
        WaitFor("正常","离线",true);
        File.WriteAllText("enable","ok");
        WaitFor("正常","正常",true);
        button.PerformClick();
        WaitFor("未连接","未连接",false);
        foreach (var line in model.Logs) log.WriteLine(line.TrimEnd());
        form.Close();
    }
}
