using System;
using System.IO;
using System.IO.MemoryMappedFiles;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Threading;
using Forms = System.Windows.Forms;

namespace ClaudeManager {
partial class Manager {
    const string channel=@"Local\CCDStudio3003.v2.";
    [DllImport("kernel32.dll")] static extern ulong GetTickCount64();
    static readonly string[] labels={"已暂停","仅查看素材","剪映和素材","全部编辑器"};
    DispatcherTimer liveTimer;
    TextBlock sessionText;
    Button pauseBtn;
    Forms.ToolStripMenuItem pauseItem;
    long pendingUntil;
    string liveState;
    static bool Signal(string action){
        try{
            using(var handle=EventWaitHandle.OpenExisting(channel+action,System.Security.AccessControl.EventWaitHandleRights.Modify)){
                return handle.Set();
            }
        }catch(WaitHandleCannotBeOpenedException){return false;}
         catch(UnauthorizedAccessException){return false;}
         catch(IOException){return false;}
    }
    void StudioPanel(){
        if(Signal("Show"))Flash("已请求唤回 3003 本机控制面板。");
        else Run(Request("studio3003"),"打开 3003 授权面板");
    }
    void Halt(){
        if(!Signal("Pause")){
            Reveal();Flash("未能发出暂停请求，请在 3003 控制面板确认授权状态。");return;
        }
        pendingUntil=(long)GetTickCount64()+3500;
        Flash("已请求暂停 3003，正在等待面板确认。");
        UpdateLive();
    }
    static string GetLive(out bool mayPause,out bool confirmed){
        mayPause=false;confirmed=false;
        try{
            using(var map=MemoryMappedFile.OpenExisting(channel+"Status",MemoryMappedFileRights.Read))
            using(var view=map.CreateViewAccessor(0,24,MemoryMappedFileAccess.Read)){
                long stamp=view.ReadInt64(0);
                int mode=view.ReadInt32(8),sec=view.ReadInt32(12),count=view.ReadInt32(16);
                long age=(long)GetTickCount64()-stamp;
                mayPause=true;
                if(view.ReadInt32(20)!=2||age>3500||age<0||mode< -1||mode>3||sec<0||sec>7200||count<0||view.ReadInt64(0)!=stamp)
                    return "状态待确认，请检查控制面板";
                if(mode<1){
                    mayPause=false;confirmed=true;
                    return mode<0?"等待桌面连接  ·  未授权":"已连接  ·  控制已暂停";
                }
                return labels[mode]+"   ·   "+count+" 个目录   ·   剩余 "+(sec/60).ToString("00")+":"+(sec%60).ToString("00");
            }
        }catch(FileNotFoundException){return "面板未打开";}
         catch(Exception){mayPause=true;return "状态待确认，请检查控制面板";}
    }
    void UpdateLive(){
        bool mayPause,confirmed;
        string info=GetLive(out mayPause,out confirmed);
        if(pendingUntil>0){
            if(confirmed){pendingUntil=0;Flash("3003 已确认暂停。");}
            else if((long)GetTickCount64()>pendingUntil){
                pendingUntil=0;Flash("暂停尚未确认，请检查 3003 控制面板。");
                if(tray!=null&&tray.Visible)tray.ShowBalloonTip(5000,"3003 暂停未确认","请打开控制面板核对状态。",Forms.ToolTipIcon.Warning);
            }
        }
        liveState=info;
        if(sessionText!=null){
            sessionText.Text="本机授权    "+info;
            sessionText.Foreground=B(mayPause?green:muted);
        }
        if(pauseBtn!=null)pauseBtn.Visibility=mayPause?Visibility.Visible:Visibility.Collapsed;
        if(pauseItem!=null&&!pauseItem.IsDisposed)pauseItem.Enabled=mayPause;
        if(tray!=null&&tray.Visible)tray.Text="Claude 环境管理器\n3003  "+info;
    }
    FrameworkElement LiveBar(){
        var p=new DockPanel();
        pauseBtn=Btn("立即暂停",Halt,"#FFEDE9",red,null,29);
        Put(p,pauseBtn,Dock.Right);
        sessionText=T("",muted,12.5);
        Put(p,sessionText);
        var b=Box(p,"#F4F7FB",7);
        b.Padding=M(12,4,7,4);b.Margin=M(16,0,16,12);
        b.MinHeight=37;
        UpdateLive();
        return b;
    }
    void AttachLiveMenu(Forms.ContextMenuStrip menu){
        menu.Items.Add("3003 本机控制",null,(s,e)=>StudioPanel());
        pauseItem=new Forms.ToolStripMenuItem("暂停 3003 授权",null,(s,e)=>Halt());
        menu.Items.Add(pauseItem);
        menu.Items.Add(new Forms.ToolStripSeparator());
        UpdateLive();
    }
}
}
