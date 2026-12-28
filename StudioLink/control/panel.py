"""The local authorization window. Opening or restoring never grants access."""
import math
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

PAPER,INK,MUTED,BLUE,NAV = '#ffffff','#192c43','#526a81','#205dd0','#14253c'
HELP = ('只读取选定目录，支持列出素材、查看参数和预览画面。',
        '可读取选定素材，并查看、操作前台剪映窗口。可修改工程。',
        '可读取选定素材并操作剪映、Photoshop 和 Premiere。可修改工程。')
NOTICE = '路径、文件名和画面可能发送给 Claude。涉及患者或院内资料，请确认授权并脱敏。'

def run(session,signals,title,default,modes,minutes,validate):
    root=tk.Tk()
    root.configure(bg=PAPER)
    root.option_add('*Font',('Microsoft YaHei UI',10))
    root.title(title)
    def line(parent,text='',color=INK,size=10,bold=False,**kw):
        return tk.Label(parent,text=text,fg=color,bg=parent.cget('bg'),font=('Microsoft YaHei UI',size,'bold' if bold else 'normal'),
                        anchor='w',justify='left',padx=0,pady=0,**kw)
    def group(parent,bg=PAPER,**kw):
        f=tk.Frame(parent,bg=bg,**kw)
        f.pack(fill='x')
        return f
    def btn(p,text,fn,fill='#eaf1ff',color=BLUE):
        return tk.Button(p,text=text,command=fn,bg=fill,fg=color,relief='flat',borderwidth=0,
                         padx=12,pady=7,cursor='hand2',activebackground='#c4dafa',activeforeground=INK,
                         disabledforeground='#8494a8',font=('Microsoft YaHei UI',10))
    top=group(root,NAV,padx=22,pady=15)
    head=line(top,'3000   本机控制',PAPER,15,True);head.pack(side='left')
    state=line(top,'已暂停','#b9cee9',11,True);state.pack(side='right')
    pane=group(root,padx=22,pady=14)
    connection=line(pane,color=MUTED);connection.pack(fill='x')
    def heading(t):
        line(pane,t,size=11,bold=True).pack(fill='x',pady=(13,6))
    scope=tk.IntVar(value=1)
    duration=tk.IntVar(value=120)
    switches=[]
    def options(values,labels,var):
        row=group(pane)
        for i,(value,caption) in enumerate(zip(values,labels)):
            row.columnconfigure(i,weight=1,uniform='seg')
            choice=tk.Radiobutton(row,text=caption,value=value,variable=var,indicatoron=False,
                                  bg='#edf2f8',fg=INK,selectcolor='#cce2ff',relief='flat',
                                  activebackground='#d7e8ff',borderwidth=0,offrelief='flat',
                                  disabledforeground='#546175',pady=7,cursor='hand2')
            choice.grid(row=0,column=i,sticky='ew',padx=(0,4 if i<len(labels)-1 else 0))
            switches.append(choice)
    heading('授权范围')
    options(range(3),modes,scope)
    scope_info=line(pane,color=MUTED)
    scope_info.pack(anchor='w',pady=(6,0))
    def describe(*a):
        scope_info.config(text=HELP[scope.get()])
    scope.trace_add('write',describe);describe()
    heading('本次可读的素材目录')
    area=group(pane)
    paths=tk.Listbox(area,height=3,width=55,exportselection=False,selectmode='extended',relief='flat',
                     highlightthickness=1,highlightbackground='#cbd8e7',bg='#f8fafe',fg=INK,
                     selectbackground='#cce2ff',selectforeground=INK,font=('Microsoft YaHei UI',10))
    scrolly=ttk.Scrollbar(area,orient='vertical',command=paths.yview)
    scrolly.pack(side='right',fill='y')
    paths.pack(side='left',fill='both',expand=True)
    scroll=ttk.Scrollbar(pane,orient='horizontal',command=paths.xview)
    scroll.pack(fill='x')
    paths.configure(xscrollcommand=scroll.set,yscrollcommand=scrolly.set)
    if default.is_dir():paths.insert('end',str(default))
    def add(initial=None):
        if session.is_set():return
        if initial is not None and not initial.is_dir():
            messagebox.showwarning(title,'该目录或磁盘暂不可用。\n'+str(initial),parent=root);return
        selected=filedialog.askdirectory(parent=root,mustexist=True,title='请选择本次使用的素材子目录',initialdir=str(initial or default))
        if not selected:return
        try:
            path=str(validate(selected,session.bases))
            if path not in paths.get(0,'end'):paths.insert('end',path)
            paths.see(paths.get(0,'end').index(path))
        except ValueError as exc:
            messagebox.showwarning(title,str(exc)+'\n请用「常用位置」选择素材目录。',parent=root)
    def remove():
        if session.is_set():return
        for i in reversed(paths.curselection()):paths.delete(i)
    folders=group(pane,pady=5)
    choose=btn(folders,'添加目录',add)
    quick=tk.Menubutton(folders,text='常用位置 ▾',bg='#eaf1ff',fg=BLUE,padx=12,pady=7,cursor='hand2',relief='flat')
    menu=tk.Menu(quick,tearoff=False)
    for base in session.bases:
        menu.add_command(label=str(base),command=lambda b=base:add(b))
    quick.configure(menu=menu)
    delete=btn(folders,'移除所选',remove,'#f0f3f7',MUTED)
    for control in (choose,quick,delete):
        control.pack(side='left',padx=(0,7));switches.append(control)
    count=line(folders,color=MUTED);count.pack(side='right')
    heading('授权时长')
    options(minutes,['15 分钟','30 分钟','1 小时','2 小时'],duration)
    line(pane,NOTICE,'#895118',9,wraplength=520).pack(fill='x',pady=(12,0))
    activity=line(pane,color=MUTED,size=9);activity.pack(fill='x',pady=(5,12))
    def grant():
        ticket=session.serial
        dirs=paths.get(0,'end')
        slot=scope.get()
        length=duration.get()
        prompt=f'{modes[slot]}  ·  {length} 分钟\n{HELP[slot]}\n\n本次可读目录\n'+('\n'.join(dirs) or '无')+'\n\n'+NOTICE+'\n\n确认开启此次授权？'
        if messagebox.askyesno(title,prompt,parent=root,default='no',icon='warning'):
            try:session.grant(dirs,serial=ticket,minutes=length,mode=slot)
            except (RuntimeError,ValueError) as exc:messagebox.showwarning(title,str(exc),parent=root)
    def close():
        session.close();root.destroy()
    actions=group(pane)
    start=btn(actions,'开启授权',grant,BLUE,PAPER)
    pause=btn(actions,'暂停  Esc',session.pause,'#ffede9','#a23729')
    start.pack(side='left',padx=(0,8));pause.pack(side='left')
    btn(actions,'关闭连接',close,'#f0f3f7',INK).pack(side='right')
    def poll():
        if signals.sync(session):
            root.deiconify();root.lift();root.attributes('-topmost',True)
            root.after(140,lambda:root.attributes('-topmost',False))
        left=math.ceil(session.remaining())
        caption=f'已开启   {left//60:02d}:{left%60:02d}' if left else '已暂停'
        state.configure(text=caption,fg='#74e0ba' if left else '#c5d8f0')
        root.title(title+' · '+caption)
        connection.configure(text=session.message+('   ·   '+modes[scope.get()] if left else '   ·   尚未授权'))
        count.configure(text=f'{paths.size()} 个目录')
        activity.configure(text=session.activity or '在面板按 Esc 或从管理器托盘菜单暂停。断开后需重新授权。')
        for btn0 in switches:btn0.configure(state='disabled' if left else 'normal')
        ok=session.connected.is_set() and not left and (scope.get()!=0 or paths.size())
        start.configure(state='normal' if ok else 'disabled',bg=BLUE if ok else '#e3eaf2')
        pause.configure(state='normal' if left else 'disabled')
        root.after(300,poll)
    root.bind('<Escape>',lambda _:session.pause())
    root.protocol('WM_DELETE_WINDOW',close)
    poll()
    root.update_idletasks()
    if root.winfo_reqheight()>root.winfo_screenheight()-70:
        root.tk.call('tk','scaling',max(.75,float(root.tk.call('tk','scaling'))*.84))
    root.mainloop()
