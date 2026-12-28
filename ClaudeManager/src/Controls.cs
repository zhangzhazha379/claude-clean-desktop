using System;
using System.IO;
using System.Linq;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Threading.Tasks;
using System.Windows.Controls.Primitives;
using System.Diagnostics;
using Forms=System.Windows.Forms;
using Row=System.Collections.Generic.Dictionary<string,object>;

namespace ClaudeManager {
partial class Manager {
    bool dialog;
    void More(Row row,Button anchor){
        var cm=new ContextMenu{FontFamily=FontFamily,FontSize=14,MinWidth=156,PlacementTarget=anchor,Placement=PlacementMode.Bottom};
        Action<string,Action> add=(name,click)=>{
            var menuItem=new MenuItem{Header=name,Padding=M(10,7,16,7)};
            menuItem.Click+=(s,e)=>click();
            cm.Items.Add(menuItem);
        };
        add("环境详情",()=>Details(row));
        if(row.Get("kind")=="studio")add("3003 本机控制",StudioPanel);
        add("编辑名称与备注",()=>Edit(row,false));
        if(row.Get("kind")!="web"){
            cm.Items.Add(new Separator());
            add("备份数据卷…",()=>Backup(row));
        }
        if(!row.Yes("archived"))add("移至归档",()=>Archive(row));
        cm.Opened+=(s,e)=>dialog=true;cm.Closed+=(s,e)=>dialog=false;cm.IsOpen=true;
    }
    bool Ask(string title,string text){
        return MessageBox.Show(this,text,title,MessageBoxButton.YesNo,MessageBoxImage.Warning,MessageBoxResult.No)==MessageBoxResult.Yes;
    }
    string Which(Row row){
        return "「"+row.Get("name")+"」  "+(row.Get("kind")=="web"?"Edge":row.Get("id"));
    }
    void Stop(Row row){
        if(Ask("停止 "+Which(row),"已保存这套桌面中的工作吗？\n\n将停止 "+Which(row)+" 的桌面和网络容器，保留所有数据卷。未保存的更改可能丢失。其他环境和 Windows 网络保持不变。"))
            Run(Request("stop",row),"停止 "+Which(row));
    }
    void Archive(Row row){
        if(Ask("移至归档","将 "+Which(row)+" 从总览和托盘菜单隐藏，数据仍然保留且继续占用磁盘。可以随时移回。"))
            Run(Request("archive",row),"归档 "+Which(row));
    }
    void Backup(Row row){
        if(row.Get("state")!="stopped"){
            MessageBox.Show(this,"请先保存工作并停止这一套桌面。首次启动前没有可供备份的容器。","备份数据卷");return;
        }
        if(!Ask("备份 "+Which(row),"将复制本套桌面的配置、技能、桌面、下载和代码。备份可能含登录信息与私人文件，未加密。\n\n请保存到可信的本地位置。备份不包含代理配置、镜像和 Windows 上的原始素材。继续选择目录吗？"))return;
        using(var dialog=new Forms.FolderBrowserDialog{Description="选择一个本机目录，管理器将在里面新建带日期的备份文件夹。",ShowNewFolderButton=true}){
            if(dialog.ShowDialog()!=Forms.DialogResult.OK)return;
            var request=Request("backup",row);request["directory"]=dialog.SelectedPath;
            Run(request,"正在备份 "+Which(row)+"，请保持桌面停止");
        }
    }
    void Help(){
        string file=Path.GetFullPath(Path.Combine(dir,"..","README.md"));
        try{Process.Start(new ProcessStartInfo(Path.Combine(Environment.SystemDirectory,"notepad.exe"),"\""+file+"\""){UseShellExecute=false});}
        catch{MessageBox.Show(this,"说明文件在 "+file);}
    }
    static TextBlock Wrap(string text,string color=muted,double size=13){
        var t=T(text,color,size);t.TextWrapping=TextWrapping.Wrap;t.TextTrimming=TextTrimming.None;t.LineHeight=size*1.65;return t;
    }
    Window ChildWindow(string title,StackPanel panel){
        var dialog=new Window{Owner=this,Title=title,ShowInTaskbar=false,WindowStartupLocation=WindowStartupLocation.CenterOwner,
            Width=505,MaxHeight=Math.Max(465,SystemParameters.WorkArea.Height-22),SizeToContent=SizeToContent.Height,ResizeMode=ResizeMode.NoResize,
            FontFamily=FontFamily,FontSize=14,Background=B("White"),UseLayoutRounding=true};
        panel.Margin=M(24,20,24,22);
        dialog.Content=new ScrollViewer{VerticalScrollBarVisibility=ScrollBarVisibility.Auto,Content=panel};
        return dialog;
    }
    void Details(Row row){
        var body=new StackPanel();
        var dlg=ChildWindow("环境详情",body);
        body.Children.Add(T(Which(row),ink,20,true));
        var text=Wrap(row.Get("detail"));text.Margin=M(0,9);body.Children.Add(text);
        Action<string,string> entry=(key,value)=>{
            var line=Columns(96,-1);line.Margin=M(0,11);
            var label=T(key,muted,13);label.VerticalAlignment=VerticalAlignment.Top;label.Margin=M(0,2);
            Cell(line,label,0);Cell(line,Wrap(value,ink,13),1);body.Children.Add(line);
        };
        entry("备注",row.Get("note","未填写"));
        string kind=row.Get("kind");
        if(kind!="web")entry("项目",row.Get("project")+"   ·   127.0.0.1:"+row.Get("id"));
        entry("网络",row.Get("route"));
        if(kind=="studio")entry("本机控制","在 3003 内登录 Claude 客户端。打开「3003 本机控制」，选择可读目录、权限范围及 15 到 120 分钟的授权时长。可从托盘随时暂停。");
        entry("比对地址",row.Get("expected","未设定，检测只比对两个查询服务"));
        Row ck=row.Child("check");
        entry("上次检测",ck.Get("time")==""?"暂无记录":ck.Get("time")+"   "+ck.Get("region")+"   "+ck.Get("latency")+"\n"+ck.Get("detail"));
        if(metrics)entry("资源占用","CPU "+row.Get("cpu","—")+"   内存 "+row.Get("memory","—")+"\n五个数据卷合计 "+row.Get("disk","—"));
        entry("启动器",row.Get("launcher"));
        var actions=H();actions.HorizontalAlignment=HorizontalAlignment.Right;actions.Margin=M(0,20);
        var edit=Btn("编辑显示设置",()=>{dlg.Close();Edit(row,false);});actions.Children.Add(edit);
        var done=Btn("关闭",()=>dlg.Close(),blue,"White");done.Margin=M(10);done.IsCancel=true;actions.Children.Add(done);body.Children.Add(actions);
        dlg.ShowDialog();
    }
    static TextBox Field(StackPanel panel,string label,string initial,int max){
        var t=T(label,ink,13.5,true);t.Margin=M(0,13,0,6);panel.Children.Add(t);
        var box=new TextBox{Text=initial,MaxLength=max,FontSize=14,Height=34,VerticalContentAlignment=VerticalAlignment.Center,
            Padding=M(8,0,8),BorderBrush=B("#CAD6E5"),CaretBrush=B(blue)};
        System.Windows.Automation.AutomationProperties.SetName(box,label);panel.Children.Add(box);return box;
    }
    async void Edit(Row row,bool restore){
        if(busy)return;
        bool create=row==null;
        string location="";
        if(restore){
            var file=new Microsoft.Win32.OpenFileDialog{Title="选择本人可信备份中的 manifest.json",Filter="备份清单|manifest.json",CheckFileExists=true,Multiselect=false};
            if(file.ShowDialog(this)!=true)return;
            location=Path.GetDirectoryName(file.FileName);
        }
        string port="";
        if(create){
            busy=true;task="正在检查本机空闲端口";ShowFoot();content.IsEnabled=false;side.IsEnabled=false;
            try{
                var response=await Task.Run(()=>Call(Request("port")));port=response.Get("port");
            }catch(Exception e){MessageBox.Show(this,e.Message,"检查新桌面端口",MessageBoxButton.OK,MessageBoxImage.Warning);return;}
            finally{busy=false;task="";content.IsEnabled=true;side.IsEnabled=true;ShowFoot();}
        }
        var p=new StackPanel();string heading=restore?"从备份恢复到新桌面":create?"新建隔离桌面":"编辑显示设置";
        var win=ChildWindow(heading,p);
        p.Children.Add(T(heading,ink,20,true));
        var info=Wrap(restore?"仅使用本人可信备份。将复制备份内的文件和登录资料到新的数据卷。恢复后共用 3001 的网络设置，原环境保留。":
            create?"新桌面使用独立的五个数据卷，沿用 3001 的网络设置。首次打开时才启动容器。":"只修改管理器中的显示信息。端口、启动器和网络配置保持不变。",create?amber:muted,13);
        info.Margin=M(0,8);p.Children.Add(info);
        var name=Field(p,"显示名称",create?(restore?"恢复桌面 ":"新桌面 ")+port:row.Get("name"),24);
        TextBox portBox=null;
        if(create)portBox=Field(p,"本机端口  ·  3100 至 3999",port,4);
        var note=Field(p,"用途或账号备注  ·  请勿填写密码",create?"":row.Get("note"),100);
        var expected=Field(p,"检测时比对的公网 IP  ·  可留空",create?"":row.Get("expected"),48);

        var caption=T("标识颜色",ink,13.5,true);caption.Margin=M(0,12,0,7);p.Children.Add(caption);
        var choices=H();var colorButtons=new RadioButton[6];int pos=create?0:Math.Max(0,Array.IndexOf(colors,row.Get("color")));
        for(int k=0;k<6;k++){
            var mark=Box(null,hex[k],6);mark.Width=23;mark.Height=23;
            var choice=new RadioButton{Content=mark,GroupName="color",Margin=M(0,0,19),IsChecked=k==pos,VerticalContentAlignment=VerticalAlignment.Center,ToolTip=new[]{"蓝","绿","紫","橙","粉","灰"}[k]};
            colorButtons[k]=choice;choices.Children.Add(choice);
        }
        p.Children.Add(choices);
        var act=H();act.HorizontalAlignment=HorizontalAlignment.Right;act.Margin=M(0,23);
        var cancel=Btn("取消",()=>win.Close());cancel.IsCancel=true;act.Children.Add(cancel);
        var save=Btn(restore?"恢复到新桌面":create?"创建桌面":"保存",()=>{
            int n=0;
            if(String.IsNullOrWhiteSpace(name.Text)||(create&&(!int.TryParse(portBox.Text,out n)||n<3100||n>3999))){
                MessageBox.Show(win,"请填写名称并核对端口。");return;
            }
            var req=Request(restore?"restore":create?"create":"edit",row);
            req["name"]=name.Text.Trim();req["color"]=colors[Array.FindIndex(colorButtons,b=>b.IsChecked==true)];
            req["note"]=note.Text.Trim();req["expected"]=expected.Text.Trim();
            if(create)req["port"]=n;
            if(restore)req["directory"]=location;
            win.Close();Run(req,restore?"正在校验并恢复到新桌面，可能需要几分钟":create?"创建独立桌面":"保存显示设置");
        },blue,"White");save.IsDefault=!restore;save.Margin=M(10);act.Children.Add(save);p.Children.Add(act);
        win.Loaded+=(s,e)=>{name.Focus();name.SelectAll();};win.ShowDialog();
    }
}
}
