using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;
using System.Windows;
using System.Windows.Controls;
using System.Windows.Controls.Primitives;
using System.Windows.Markup;
using System.Windows.Media;
using System.Windows.Threading;
using System.Windows.Input;
using System.Windows.Shapes;
using Row = System.Collections.Generic.Dictionary<string,object>;
using Path = System.IO.Path;

namespace ClaudeManager {
partial class Manager {
    const string ink="#192C43",muted="#536C86",blue="#235DD6",edge="#DFE6EF",bg="#F3F6FA",green="#097153",amber="#945609",red="#AC3E34",navy="#14253C";
    static string[] colors={"blue","mint","violet","orange","rose","slate"};
    static string[] hex={"#2563D8","#058367","#7153BD","#B46018","#BA4672","#537191"};
    static string[] tints={"#E9F1FF","#E0F6EE","#F0EBFF","#FEF0E0","#FDE9F2","#E6EDF5"};
    static Brush B(string s){var b=(SolidColorBrush)(new BrushConverter().ConvertFromString(s));b.Freeze();return b;}
    static Thickness M(double l=0,double t=0,double r=0,double b=0){return new Thickness(l,t,r,b);}
    static StackPanel H(){return new StackPanel{Orientation=Orientation.Horizontal,VerticalAlignment=VerticalAlignment.Center};}
    static TextBlock T(string text,string color=ink,double size=14,bool strong=false){
        return new TextBlock{Text=text,Foreground=B(color),FontSize=size,FontWeight=strong?FontWeights.SemiBold:FontWeights.Normal,VerticalAlignment=VerticalAlignment.Center,TextTrimming=TextTrimming.CharacterEllipsis};
    }
    static TextBlock I(string icon,string color,double size=16){
        var glyph=T(icon,color,size);glyph.FontFamily=new FontFamily("Segoe MDL2 Assets");glyph.HorizontalAlignment=HorizontalAlignment.Center;return glyph;
    }
    static Border Box(UIElement child,string color,double radius=10){
        return new Border{Child=child,Background=B(color),CornerRadius=new CornerRadius(radius)};
    }
    static Ellipse Dot(string color){
        return new Ellipse{Width=7,Height=7,Fill=B(color),VerticalAlignment=VerticalAlignment.Center,Margin=M(0,1,7)};
    }
    static void Put(DockPanel parent,UIElement child,Dock dock=Dock.Top){DockPanel.SetDock(child,dock);parent.Children.Add(child);}
    static ControlTemplate btnTemplate=(ControlTemplate)XamlReader.Parse(
        @"<ControlTemplate xmlns='http://schemas.microsoft.com/winfx/2006/xaml/presentation' TargetType='Button'>
          <Border Name='base' Background='{TemplateBinding Background}' BorderBrush='{TemplateBinding BorderBrush}' BorderThickness='{TemplateBinding BorderThickness}' CornerRadius='7' Padding='{TemplateBinding Padding}'>
            <ContentPresenter VerticalAlignment='Center' HorizontalAlignment='{TemplateBinding HorizontalContentAlignment}'/>
          </Border>
          <ControlTemplate.Triggers>
            <Trigger Property='IsMouseOver' Value='True'><Setter TargetName='base' Property='BorderBrush' Value='#6C99DC'/></Trigger>
            <Trigger Property='IsPressed' Value='True'><Setter TargetName='base' Property='Opacity' Value='0.65'/></Trigger>
            <Trigger Property='IsKeyboardFocused' Value='True'><Setter TargetName='base' Property='BorderBrush' Value='#578DE8'/></Trigger>
            <Trigger Property='IsEnabled' Value='False'><Setter TargetName='base' Property='Opacity' Value='0.63'/></Trigger>
          </ControlTemplate.Triggers></ControlTemplate>");
    static Button Btn(string text,Action click,string fill="White",string color=ink,string glyph=null,double height=34){
        var btn=new Button{Background=B(fill),Foreground=B(color),Cursor=Cursors.Hand,Height=height,Template=btnTemplate,Padding=M(11,0,11),
            BorderBrush=B(fill=="White"?edge:fill),BorderThickness=new Thickness(1),VerticalAlignment=VerticalAlignment.Center,HorizontalContentAlignment=HorizontalAlignment.Center};
        var body=H();
        if(glyph!=null){var ico=I(glyph,color,15);ico.Margin=M(0,0,text==""?0:7);body.Children.Add(ico);}
        if(text!="")body.Children.Add(T(text,color,13.5,fill==blue));
        btn.Content=body;btn.Click+=(s,e)=>click();
        System.Windows.Automation.AutomationProperties.SetName(btn,text);
        return btn;
    }
    static Grid Columns(params double[] widths){
        var grid=new Grid();
        foreach(double w in widths)grid.ColumnDefinitions.Add(new ColumnDefinition{Width=w>0?new GridLength(w):new GridLength(-w,GridUnitType.Star)});
        return grid;
    }
    static void Cell(Grid g,UIElement c,int i){Grid.SetColumn(c,i);g.Children.Add(c);}
    static StackPanel Pair(string top,string bottom,string color=ink,double size=14,bool bold=false){
        var p=new StackPanel{VerticalAlignment=VerticalAlignment.Center};
        var a=T(top,color,size,bold);var b=T(bottom,muted,12.5);b.Margin=M(0,5,0);p.Children.Add(a);p.Children.Add(b);return p;
    }
    StackPanel side,listing,toolbox;
    DockPanel content;
    TextBlock heading,subheading,foot,stamp;
    Border warning;
    ScrollViewer scroll;
    Manager(){
        Title="Claude 环境管理器";
        WindowStartupLocation=WindowStartupLocation.CenterScreen;
        Width=preview?1152:Math.Min(1160,SystemParameters.WorkArea.Width-24);
        Height=preview?750:Math.Min(765,SystemParameters.WorkArea.Height-22);
        MinWidth=950;MinHeight=570;Background=B(bg);
        FontFamily=new FontFamily("Microsoft YaHei UI");UseLayoutRounding=true;
        TextOptions.SetTextFormattingMode(this,TextFormattingMode.Display);
        var root=Columns(194,-1);Content=root;
        var rail=new DockPanel{Background=B(navy)};
        Cell(root,rail,0);
        var brand=H();brand.Margin=M(21,27,12,28);
        var square=new UniformGrid{Rows=2,Columns=2,Width=35,Height=35};
        foreach(var h in new[]{"#80ACFF","#50DEC5","#F6FAFF","#8896FF"}){
            var tile=Box(null,h,3.7);tile.Margin=new Thickness(2);square.Children.Add(tile);
        }
        brand.Children.Add(square);
        var title=new StackPanel{Margin=M(11)};
        title.Children.Add(T("Claude","White",19,true));
        title.Children.Add(T("环境管理器","#ADC1D9",12.5));
        brand.Children.Add(title);Put(rail,brand);
        var railFoot=new StackPanel{Margin=M(20,8,14,21)};
        toolbox=new StackPanel();railFoot.Children.Add(toolbox);
        var hint=T("最小化后可从托盘打开","#A5B8D1",12);hint.Margin=M(0,12);
        railFoot.Children.Add(hint);Put(rail,railFoot,Dock.Bottom);
        side=new StackPanel{Margin=M(12)};side.Margin=M(12,0,12);Put(rail,side);
        content=new DockPanel{Margin=M(25,25,25,14)};
        Cell(root,content,1);
        var header=new DockPanel();
        var primary=H();
        var refresh=Btn("刷新",()=>{var unused=Refresh();},"White",ink,"\uE72C",37);primary.Children.Add(refresh);
        var create=Btn("新建桌面",()=>Edit(null,false),blue,"White","\uE710",37);create.Margin=M(10);
        primary.Children.Add(create);Put(header,primary,Dock.Right);
        var identity=new StackPanel();
        heading=T("环境总览",ink,24,true);
        subheading=T("正在读取本机环境…",muted,13);subheading.Margin=M(0,5);
        identity.Children.Add(heading);identity.Children.Add(subheading);Put(header,identity);
        Put(content,header);
        var bottom=new DockPanel{Margin=M(0,10,0,0)};
        stamp=T("",muted,12);stamp.Margin=M(10);Put(bottom,stamp,Dock.Right);
        foot=T("仅读取本机状态，检测出口时才会访问外部查询服务。",muted,12.5);Put(bottom,foot);Put(content,bottom,Dock.Bottom);
        warning=Box(null,"#FFF3DB",8);warning.Padding=M(14,10,14,10);warning.Margin=M(0,18);warning.Visibility=Visibility.Collapsed;
        Put(content,warning);
        scroll=new ScrollViewer{VerticalScrollBarVisibility=ScrollBarVisibility.Auto,HorizontalScrollBarVisibility=ScrollBarVisibility.Disabled};
        listing=new StackPanel();scroll.Content=listing;Put(content,scroll);
        Render();
        if(!preview){
            timer=new DispatcherTimer{Interval=TimeSpan.FromSeconds(15)};
            timer.Tick+=(s,e)=>{if(IsVisible&&IsActive&&!busy&&!dialog&&!metrics){var t=Refresh(true);}ShowFoot();};
            SetupTray();
            Loaded+=async(s,e)=>{await Refresh();timer.Start();};
        }
    }
    void SetFoot(string text){foot.Text=text;foot.ToolTip=text;}
    void Flash(string text){lastMsg=text;msgUntil=DateTime.Now.AddSeconds(12);ShowFoot();}
    void ShowFoot(){
        SetFoot(busy?task+"…":DateTime.Now<msgUntil?lastMsg:metrics?"资源数据仅在本页采集，暂停使用的桌面仍会占用磁盘。":"关闭窗口后，桌面容器仍会运行。停止前请先保存工作。");
    }
    void Nav(string label,string icon,Action action,bool selected=false){
        var b=Btn(label,action,selected?"#294366":navy,selected?"White":"#C7D7EB",icon,41);
        b.HorizontalContentAlignment=HorizontalAlignment.Left;b.Margin=M(0,1,0,2);side.Children.Add(b);
    }
    void Category(string text){
        var t=T(text,"#9EB3CC",12);t.Margin=M(11,21,0,7);side.Children.Add(t);
    }
    void Service(string text,bool good){
        var p=H();p.Margin=M(0,9);p.Children.Add(Dot(good?"#5CD8B8":"#EDB56C"));p.Children.Add(T(text,"#D1E1F4",12.5));toolbox.Children.Add(p);
    }
    void Alert(string title,string text,bool warn=true){
        warning.Visibility=Visibility.Visible;
        var block=new DockPanel();var icon=I("\uE7BA",amber,15);icon.Margin=M(0,0,9);Put(block,icon,Dock.Left);
        var t=T(title+"   "+text,amber,13);t.TextWrapping=TextWrapping.Wrap;t.ToolTip=t.Text;
        Put(block,t);warning.Child=block;
    }
    void Change(bool arc,bool stats){
        archived=arc;metrics=stats;scroll.ScrollToTop();Render();var unused=Refresh();
    }
    void Render(){
        side.Children.Clear();toolbox.Children.Clear();listing.Children.Clear();
        Nav("环境总览","\uE80F",()=>Change(false,false),!archived&&!metrics);
        Nav("资源占用","\uE9D9",()=>Change(false,true),!archived&&metrics);
        Nav("已归档  "+rows.Count(r=>r.Yes("archived")),"\uE7B8",()=>Change(true,false),archived);
        Category("数据管理");
        Nav("从备份恢复","\uE777",()=>Edit(null,true));
        Category("本机工具");
        Nav("3003 本机控制","\uE7F4",StudioPanel);
        Nav("3000 本机控制","\uE7F4",()=>Run(Request("studio"),"打开 3000 本机控制面板"));
        Nav("网络配置目录","\uE774",()=>Run(Request("pilot"),"打开网络配置目录"));
        Nav("使用说明","\uE897",()=>Help());
        if(status.Count>0){
            Service(status.Yes("docker")?"Docker 正在运行":"Docker 未连接",status.Yes("docker"));
            Service("仅本机访问",true);
        }
        var desktops=rows.Where(x=>x.Yes("archived")==archived&&x.Get("kind")!="web").ToList();
        var sites=rows.Where(x=>x.Yes("archived")==archived&&x.Get("kind")=="web").ToList();
        stamp.Text=status.Count==0?"":"本机状态   "+status.Get("time");
        heading.Text=archived?"已归档":metrics?"资源占用":"环境总览";
        subheading.Text=status.Count==0?"正在读取本机状态…":archived?"已隐藏的环境仍保留原配置和数据。":metrics?"每套桌面的 CPU 和内存包含桌面与网络容器。":
            String.Format("{0} 套隔离桌面，{1} 套运行中    /    {2} 个独立网页",desktops.Count,desktops.Count(x=>x.Get("state")=="running"),sites.Count);
        warning.Visibility=Visibility.Collapsed;
        if(status.Count>0&&!archived){
            if(!status.Yes("docker"))Alert("Docker 未连接","可使用「打开」请求启动 Docker Desktop。");
            else if(desktops.Any(r=>r.Get("state")=="partial"||(r.Get("state")=="running"&&!r.Yes("http"))))
                Alert("有桌面尚未就绪","请在对应行查看状态，或等待启动完成后刷新。");
        }
        if(desktops.Count>0)Section("隔离桌面",desktops,false);
        if(!metrics&&sites.Count>0)Section("备用网页",sites,true);
        if(status.Count>0&&desktops.Count==0&&(metrics||sites.Count==0)){
            var empty=Pair(archived?"还没有归档的环境":"这里还没有桌面",archived?"停止一套桌面后，在更多菜单中选择「移至归档」。":"可在右上角新建。");
            empty.Margin=new Thickness(30);listing.Children.Add(empty);
        }
        ShowFoot();
    }
    void Section(string label,List<Row> items,bool web){
        var h=new DockPanel{Margin=M(1,20,2,10)};
        var tag=T(web?"独立 Edge 配置，剪映工具请用 3003 客户端":metrics?"磁盘统计五个命名卷":"点击「···」可编辑、备份或归档",muted,12.5);
        Put(h,tag,Dock.Right);Put(h,T(label,ink,15.5,true));listing.Children.Add(h);
        var stack=new StackPanel();
        var box=Box(stack,"White",12);box.BorderBrush=B(edge);box.BorderThickness=new Thickness(1);
        listing.Children.Add(box);
        for(int k=0;k<items.Count;k++){
            if(k>0)stack.Children.Add(new Border{Background=B("#E7ECF2"),Height=1,Margin=M(16,0,16)});
            stack.Children.Add(Entry(items[k],web));
            if(!metrics&&!archived&&items[k].Get("kind")=="studio")stack.Children.Add(LiveBar());
        }
    }
    FrameworkElement Entry(Row row,bool web){
        string id=row.Get("id"),kind=row.Get("kind"),state=row.Get("state");
        bool running=state=="running",stopped=state=="stopped"||state=="missing";
        int ci=Math.Max(0,Array.IndexOf(colors,row.Get("color")));
        bool studio=kind=="studio",crown=kind=="crown"||studio;
        var g=Columns(54,-1.27,-1,-1.12,metrics?86:archived?120:studio?288:228);
        g.Margin=M(16,14,13,14);g.MinHeight=54;
        var symbol=Box(I(web?"\uE774":kind=="legacy"?"\uE8B2":"\uE7F4",hex[ci],20),tints[ci],10);
        symbol.Width=41;symbol.Height=41;symbol.HorizontalAlignment=HorizontalAlignment.Left;Cell(g,symbol,0);
        string title=row.Get("name");
        var name=Pair(title,(web?"":id+"  ·  ")+row.Get("route"),ink,15.5,true);name.Margin=M(0,0,6);
        name.ToolTip=title+"\n"+row.Get("route")+(row.Get("note")!=""?"\n"+row.Get("note"):"");Cell(g,name,1);
        if(metrics){
            var mem=Pair(row.Get("memory","—"),"内存  ·  CPU "+row.Get("cpu","—"));
            mem.ToolTip="内存 "+row.Get("memory","—")+"   CPU "+row.Get("cpu","—");Cell(g,mem,2);
            Cell(g,Pair(row.Get("disk","—"),"数据卷占用"),3);
            var more=Btn("详情",()=>Details(row),"#F0F5FF",blue);more.HorizontalAlignment=HorizontalAlignment.Right;Cell(g,more,4);
            return g;
        }
        string stat=running?(web?"浏览器运行中":"运行中"):state=="stopped"?"已停止":state=="ready"?"可打开":state=="missing"?(kind=="custom"?"待首次启动":"未创建"):state=="partial"?"部分运行":state=="offline"?"未连接":"状态未知";
        string detail=web?"独立 Edge 配置":
            running?(!row.Yes("http")?"桌面未响应":"桌面可连接"):
            state=="missing"?"打开时初始化":state=="stopped"?"数据已保留":"查看详情";
        bool issue=running&&!web&&!row.Yes("http")||state=="partial"||state=="unknown";
        var s=new StackPanel{VerticalAlignment=VerticalAlignment.Center,Margin=M(0,0,6)};
        var sh=H();sh.Children.Add(Dot(running?green:issue?"#DA9218":"#91A0B0"));sh.Children.Add(T(stat,running?green:ink,13.5,true));
        s.Children.Add(sh);var small=T(detail,issue?amber:muted,12.5);small.Margin=M(0,5);s.Children.Add(small);s.ToolTip=row.Get("detail",detail);Cell(g,s,2);
        Row check=row.Child("check");bool tested=check.Get("time").Length>=11;
        string brief=tested?check.Get("ip","检测未通过"):row.Get("note","尚未检测出口");
        var net=Pair(brief,tested?check.Get("region")+" "+check.Get("latency")+" · "+check.Get("time").Substring(6,5):row.Get("note")!=""?"尚未检测出口":row.Get("expected")!=""?"已设比对 IP":crown||web?"核对公网 IP":"核对公网 IP",tested&&!check.Yes("ok")?amber:muted,13);
        net.Margin=M(0,0,5);net.ToolTip=tested?check.Get("time")+"\n"+check.Get("detail"):row.Get("note","仅在手动检测时查询公网出口。");Cell(g,net,3);
        var actions=H();actions.HorizontalAlignment=HorizontalAlignment.Right;
        if(archived)actions.Children.Add(Btn("移回",()=>Run(Request("unarchive",row),"移回环境总览"),"#EEF4FF",blue));
        else{
            var open=Btn(stopped?"启动":"打开",()=>Run(Request("launch",row),"打开 "+title),"#EAF1FE",blue);
            open.ToolTip=crown?"打开独立桌面。":"调用此环境的独立启动器。";actions.Children.Add(open);
            if(studio){
                var panel=Btn("本机控制",StudioPanel,"#E0F6EE",green);
                panel.ToolTip="打开专属授权面板，手动选择素材目录并开启剪映操作。";panel.Margin=M(6);actions.Children.Add(panel);
            }
            var test=Btn("检测",()=>Run(Request("check",row),"检测 "+title+" 的出口"));test.Margin=M(6);
            test.ToolTip=web?"请在网页窗口内自行检查网络。":"从本桌面访问 Cloudflare 和 ipify 核对公网出口。";
            test.IsEnabled=!web&&running;actions.Children.Add(test);
            if(!web){
                var stop=Btn("停止",()=>Stop(row),"Transparent",red);stop.Margin=M(3);stop.IsEnabled=running||state=="partial";actions.Children.Add(stop);
            }
        }
        Button menu=null;
        menu=Btn("",()=>More(row,menu),"Transparent",muted,"\uE712");menu.ToolTip="详情、编辑、备份与归档";
        System.Windows.Automation.AutomationProperties.SetName(menu,"更多操作");
        actions.Children.Add(menu);Cell(g,actions,4);return g;
    }
}
}
