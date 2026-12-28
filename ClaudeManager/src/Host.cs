using System;
using System.Diagnostics;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Documents;
using System.Windows.Media;
using System.Windows.Media.Imaging;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Web.Script.Serialization;
using System.Windows.Threading;
using System.Linq;
using System.Text;
using Forms = System.Windows.Forms;
using Row = System.Collections.Generic.Dictionary<string,object>;

namespace ClaudeManager {
static class Data {
    public static string Get(this Row r,string key,string fallback=""){
        object v;
        if(r!=null && r.TryGetValue(key,out v) && v!=null && v.ToString().Length>0)return v.ToString();
        return fallback;
    }
    public static bool Yes(this Row r,string key){ return r.Get(key)=="True"; }
    public static Row Child(this Row r,string key){ return r!=null && r.ContainsKey(key)? r[key] as Row:null; }
}
partial class Manager : Window {
    static string dir=AppDomain.CurrentDomain.BaseDirectory;
    static string py=Path.GetFullPath(Path.Combine(dir,@"..\.venv\Scripts\python.exe"));
    static string exe=System.Reflection.Assembly.GetExecutingAssembly().Location;
    static bool preview;
    static EventWaitHandle activate;
    static Mutex mutex;
    static string previewPath=Path.Combine(dir,"checks");
    Forms.NotifyIcon tray;
    List<Row> rows=new List<Row>();
    Row status=new Row();
    bool busy,reading,archived,metrics,exiting,reload;
    string task="",lastMsg="";
    DateTime msgUntil;
    DispatcherTimer timer;
    Dictionary<string,DateTime> launches=new Dictionary<string,DateTime>();
    static Row Call(Row query){
        string op=query.Get("op");
        var json=new JavaScriptSerializer(){MaxJsonLength=8*1024*1024};
        string script=Path.Combine(dir,@"backend\console.py");
        if(!File.Exists(script)||!File.Exists(py))throw new Exception("找不到管理组件或本机 Python 3.12，请检查安装目录。");
        var info=new ProcessStartInfo(py,"-B -I -X utf8 \""+script+"\""){
            UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=dir,RedirectStandardInput=true,
            RedirectStandardOutput=true,RedirectStandardError=true,StandardOutputEncoding=Encoding.UTF8,
            StandardErrorEncoding=Encoding.UTF8
        };
        using(var p=Process.Start(info)){
            var output=p.StandardOutput.ReadToEndAsync();
            var errors=p.StandardError.ReadToEndAsync();
            byte[] body=Encoding.UTF8.GetBytes(json.Serialize(query));
            p.StandardInput.BaseStream.Write(body,0,body.Length);
            p.StandardInput.Close();
            bool longJob=op=="backup"||op=="restore";
            if(longJob)p.WaitForExit();
            else if(!p.WaitForExit(op=="launch"?210000:op=="stop"?150000:90000)){
                try{p.Kill();}catch{}
                throw new Exception("操作超时，请刷新状态后再试。");
            }
            string s=output.Result;
            if(p.ExitCode!=0 || s.Length==0){
                string last=errors.Result.Trim().Split('\n').Last().Split(':').First();
                throw new Exception("管理组件未能正常完成操作。"+(last.Length<45?last:""));
            }
            Row r=json.Deserialize<Row>(s);
            if(!r.Yes("ok"))throw new Exception(r.Get("message","操作失败。"));
            return r;
        }
    }
    static Row Request(string op,Row row=null){
        var req=new Row{{"op",op}}; if(row!=null)req["id"]=row.Get("id"); return req;
    }
    void ApplyStatus(Row res){
        status=res;
        rows=((System.Collections.IEnumerable)res["entries"]).Cast<Row>().ToList();
        Render();
        BuildTray();
    }
    async Task Refresh(bool quiet=false){
        if(busy||exiting)return;
        if(reading){reload=true;return;}
        reading=true;
        bool requestMetrics=metrics;
        if(!quiet)SetFoot("正在读取本机状态…");
        try{
            var res=await Task.Run(()=>Call(Request(requestMetrics?"metrics":"status")));
            if(!busy&&!exiting&&metrics==requestMetrics)ApplyStatus(res);
        }catch(Exception e){
            if(!exiting&&!busy){status=new Row();rows.Clear();Render();Alert("刷新失败",e.Message,false);}
        }finally{reading=false; if(!busy)ShowFoot();}
        if(reload){reload=false;await Refresh(true);}
    }
    async void Run(Row req,string label){
        if(busy||exiting||preview)return;
        var op=req.Get("op");
        var id=req.Get("id");
        if(op=="launch"&&launches.ContainsKey(id)&&launches[id]>DateTime.Now){
            Flash("刚刚已请求启动，请等待原启动器完成检查。");return;
        }
        busy=true;task=label;SetFoot(label+"…");content.IsEnabled=false;side.IsEnabled=false;
        try {
            var result=await Task.Run(()=>Call(req));
            if(op=="launch")launches[id]=DateTime.Now.AddSeconds(14);
            if(op=="stop")launches.Remove(id);
            string msg=result.Get("message","已完成。");
            if(op=="backup")MessageBox.Show(this,msg+"\n\n"+result.Get("path"),"备份完成",MessageBoxButton.OK,MessageBoxImage.Information);
            else if(op=="check"){
                Row check=result.Child("check");
                MessageBox.Show(this,msg+"\n\n"+check.Get("time")+"   "+check.Get("region")+"   "+check.Get("latency")+
                    "\n耗时是 HTTPS 请求平均值。结果只代表本次网络采样。",label,MessageBoxButton.OK,check.Yes("ok")?MessageBoxImage.Information:MessageBoxImage.Warning);
            } else Flash(msg);
            if(op=="create"||op=="restore"||op=="unarchive")archived=false;
        }catch(Exception e){
            MessageBox.Show(this,e.Message,label,MessageBoxButton.OK,MessageBoxImage.Warning);
            Flash("操作未完成，请核对状态。");
        }finally{
            busy=false;task="";side.IsEnabled=true;content.IsEnabled=true;
        }
        while(reading&&!exiting)await Task.Delay(80);
        await Refresh(true);
        if(op=="launch"){await Task.Delay(3500);await Refresh(true);}
    }
    void BuildTray(){
        if(tray==null)return;
        var menu=new Forms.ContextMenuStrip();
        menu.Items.Add("显示环境管理器",null,(s,e)=>Reveal());
        menu.Items.Add(new Forms.ToolStripSeparator());
        AttachLiveMenu(menu);
        foreach(var env in rows.Where(x=>!x.Yes("archived"))){
            var row=env;
            var label=row.Get("name").Replace("&","&&")+"   ·   "+(row.Get("id")=="web"?"Edge":row.Get("id"));
            menu.Items.Add(label,null,(s,e)=>{if(busy){Reveal();return;}Run(Request("launch",row),"打开 "+row.Get("name"));});
        }
        menu.Items.Add(new Forms.ToolStripSeparator());
        menu.Items.Add("退出管理器",null,(s,e)=>Close());
        var old=tray.ContextMenuStrip;
        tray.ContextMenuStrip=menu;
        if(old!=null)old.Dispose();
    }
    void Reveal(){
        if(exiting)return;
        Show();if(WindowState==WindowState.Minimized)WindowState=WindowState.Normal;
        Activate();Topmost=true;Topmost=false;Focus();
        if(!preview){var unused=Refresh(true);}
    }
    void SetupTray(){
        tray=new Forms.NotifyIcon{Icon=System.Drawing.Icon.ExtractAssociatedIcon(exe),Text="Claude 环境管理器",Visible=true};
        tray.DoubleClick+=(s,e)=>Reveal();
        BuildTray();
        liveTimer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(1)};
        liveTimer.Tick+=(s,e)=>UpdateLive();
        liveTimer.Start();
        StateChanged+=(s,e)=>{if(WindowState==WindowState.Minimized)Hide();};
        Closing+=(s,e)=>{
            if(busy){
                e.Cancel=true;Reveal();Flash("正在"+task+"，完成后可以退出。");return;
            }
            exiting=true;timer.Stop();liveTimer.Stop();
            tray.Visible=false;tray.Dispose();
        };
    }
    void Capture(string name){
        var view=(Grid)Content;Content=null;
        view.Background=Background;view.UseLayoutRounding=true;
        TextElement.SetFontFamily(view,FontFamily);
        TextOptions.SetTextFormattingMode(view,TextFormattingMode.Display);
        view.Measure(new Size(Width,Height));view.Arrange(new Rect(0,0,Width,Height));view.UpdateLayout();
        var bmp=new RenderTargetBitmap((int)Width,(int)Height,96,96,PixelFormats.Pbgra32);
        bmp.Render(view);
        Content=view;
        var enc=new PngBitmapEncoder();
        enc.Frames.Add(BitmapFrame.Create(bmp));
        using(var file=File.Create(Path.Combine(previewPath,name+".png")))enc.Save(file);
    }
    void Verify(){
        var res=Call(Request("metrics"));ApplyStatus(res);
        if(rows.Count<4)throw new Exception("环境缺失");
        using(var testIcon=System.Drawing.Icon.ExtractAssociatedIcon(exe))
        using(var testTray=new Forms.NotifyIcon{Icon=testIcon}){
            tray=testTray;
            BuildTray();
            if(testIcon==null || tray.ContextMenuStrip.Items.Count!=rows.Count(r=>!r.Yes("archived"))+7)
                throw new Exception("托盘菜单验证失败");
            tray.ContextMenuStrip.Dispose();tray=null;
        }
        Capture("overview");
        metrics=true;Render();Capture("resources");
        archived=true;Render();Capture("archive");
        archived=false;metrics=false;Width=MinWidth;Height=MinHeight;Render();Capture("compact");
        File.WriteAllText(Path.Combine(previewPath,"verify.txt"),"Desktop UI and tray menu OK. Environments: "+rows.Count+" Docker: "+res.Yes("docker")+" Studio 3003: "+liveState+
            "\n"+String.Join("\n",rows.Select(r=>r.Get("id")+" "+r.Get("state")+" "+r.Get("cpu")+" "+r.Get("memory")+" "+r.Get("disk")+" "+r.Get("detail"))));
        File.Delete(Path.Combine(previewPath,"verify-error.txt"));
    }
    [STAThread] static int Main(string[] args){
        preview=args.Contains("--verify");
        try{
            bool first;
            mutex=new Mutex(true,@"Local\CCDManagerMainWindow_v1",out first);
            activate=new EventWaitHandle(false,EventResetMode.AutoReset,@"Local\CCDManagerActivate_v1");
            if(!first&&!preview){activate.Set();return 0;}
            var app=new Application();
            var win=new Manager();
            if(preview){
                Directory.CreateDirectory(previewPath);
                win.Verify();return 0;
            }
            ThreadPool.RegisterWaitForSingleObject(activate,(s,t)=>win.Dispatcher.BeginInvoke(new Action(win.Reveal)),null,-1,false);
            app.Run(win);GC.KeepAlive(mutex);return 0;
        }catch(Exception e){
            if(preview)File.WriteAllText(Path.Combine(previewPath,"verify-error.txt"),e.ToString());
            else MessageBox.Show(e.Message,"Claude 环境管理器",MessageBoxButton.OK,MessageBoxImage.Error);
            return 1;
        }
    }
}
}
