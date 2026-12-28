"""Fixed local operations called by the Windows UI. JSON on stdin and stdout only."""
import datetime
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
APP = HERE.parent
BASE = APP.parent
DATA = APP / 'data'
CONFIG = DATA / 'settings.json'
sys.path.insert(0, str(HERE))
import runtime
import provision

COLORS = ('blue','mint','violet','orange','rose','slate')
SPECS = {
    '3003': ('Studio 剪映工作台','studio','ccdstudio','GoldCage-Studio','orange','CrownLA'),
    '3001': ('Lab 桌面','lab','ccdlab','GoldCage-Lab','blue','独立代理'),
    '3002': ('Crown 桌面','crown','ccdcrown','GoldCage-Crown','violet','WireGuard'),
    '3000': ('剪映工作台','legacy','ccdclassic','StudioLink','mint','旧环境'),
    'web': ('独立网页','web','','CrownLA','slate','Edge · 系统网络'),
}

def now():
    return datetime.datetime.now().strftime('%m-%d %H:%M:%S')

def meta(name,color,note='',expected=''):
    if not isinstance(name,str) or not 1<=len(name.strip())<=24 or color not in COLORS:
        raise RuntimeError('请填入 1 到 24 个字的名称并选择颜色。')
    if not isinstance(note,str) or len(note)>100 or any(ord(ch)<32 for ch in name+note):
        raise RuntimeError('备注最长 100 个字，请删除换行或特殊字符。')
    if expected.strip():
        try:
            addr=ipaddress.ip_address(expected.strip())
            if not addr.is_global or addr.is_multicast or '%' in str(addr):
                raise ValueError()
            expected=str(addr)
        except ValueError:
            raise RuntimeError('比对地址须为一个公网 IP，留空则只显示实测结果。') from None
    return dict(name=name.strip(),color=color,note=note.strip(),expected=expected.strip())

def base_item(key):
    if key in SPECS:
        name,kind,project,folder,color,route=SPECS[key]
        folder=BASE/folder
        if kind!='web': route=provision.route(key)
        elif (BASE/'network/wireguard.local.json').exists(): route='Edge · WireGuard'
        launcher=folder/('claude_window.py' if kind=='web' else 'open_claude.py')
        item=dict(id=key,project=project,port=0 if kind=='web' else int(key),folder=str(folder),
                  launcher=str(launcher),kind=kind,route=route)
    elif re.fullmatch(r'3[1-9][0-9]{2}',key):
        item=provision.get_item(int(key))
        item['route']=provision.route(key)
        name,color='桌面 '+key,'blue'
    else:
        raise RuntimeError('没有该环境。')
    item.update(meta(name,color))
    item.update(archived=False,check={})
    return item

def load():
    items={k:base_item(k) for k in SPECS}
    if not CONFIG.exists(): return items
    try:
        settings=json.loads(CONFIG.read_text(encoding='utf-8'))
        if settings['version']!=1: raise ValueError()
        for key,values in settings['entries'].items():
            item=base_item(key)
            item.update(meta(**{k:values[k] for k in ('name','color','note','expected')}))
            item['archived']=bool(values.get('archived'))
            if isinstance(values.get('check'),dict):
                item['check']=values['check']
            items[key]=item
        return items
    except (OSError,KeyError,TypeError,ValueError,AttributeError,RuntimeError):
        raise RuntimeError('无法读取 data 下的 settings.json。请检查文件或从 settings.bak 恢复，原记录未覆盖。') from None

def save(items):
    DATA.mkdir(exist_ok=True)
    entries={k:{f:v[f] for f in ('name','color','note','expected','archived','check')} for k,v in items.items()}
    content=json.dumps({'version':1,'entries':entries},ensure_ascii=False,indent=2)
    try:
        with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=DATA,delete=False) as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        if CONFIG.is_file():
            backup=CONFIG.with_suffix('.bak')
            backup.write_bytes(CONFIG.read_bytes())
        os.replace(f.name,CONFIG)
    except OSError:
        raise RuntimeError('本地记录无法保存。请检查目录权限和磁盘空间。') from None

def health(item):
    import diagnostics
    return diagnostics.check(item)

def tool(kind):
    if kind=='studio3003':
        target=BASE/'GoldCage-Studio/control/host.py'
    elif kind=='studio':
        target=BASE/'StudioLink/control/host.py'
    elif kind=='pilot':
        os.startfile(str(BASE/'network'))
        return '已打开网络配置目录。'
    else:
        raise RuntimeError('未知工具。')
    if not target.is_file(): raise RuntimeError('找不到原工具，请检查原安装目录。')
    flags=['-I','-B']
    subprocess.Popen([Path(sys.executable).with_name('pythonw.exe'),*flags,str(target)],cwd=target.parent,
                     stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    return '请在 Studio 3003 面板选择目录并手动授权。' if kind=='studio3003' else '已调用原工具。'

def command(req):
    op=req['op']
    if op in ('pilot','studio','studio3003'):
        return {'message':tool(op)}
    items=load()
    if op in ('status','metrics'):
        snap=runtime.snapshot(list(items.values()),metrics=op=='metrics')
        rows=[]
        for k,item in items.items():
            status=snap['items'].get(k,{'state':'unknown'})
            rows.append(dict(item,**status))
        return dict(entries=rows,wireguard=snap['wireguard'],docker=snap['docker'],time=now())
    if op=='port':
        return {'port':provision.available_port()}
    if op in ('create','restore'):
        port=int(req['port'])
        if not 3100<=port<=3999 or str(port) in items:
            raise RuntimeError('端口已登记或超出范围。请选择 3100 至 3999 间未使用的端口。')
        values=meta(req['name'],req['color'],req['note'],req.get('expected',''))
        if op=='restore':
            import volumes
            volumes.validate(req['directory'])
        item=base_item(str(port))
        item.update(provision.create(port))
        if op=='restore':
            try:
                volumes.restore(item,req['directory'])
            except (OSError,RuntimeError) as e:
                raise RuntimeError('恢复未完成，新目录未登记，未改动原环境。请保留现场并换一个端口重试。'+str(e)) from None
        item.update(values)
        items[str(port)]=item
        save(items)
        return {'message':('已恢复到新桌面 ' if op=='restore' else '已创建独立桌面 ')+str(port)+'。首次启动请点「打开」。'}
    item=items.get(req.get('id'))
    if item is None: raise RuntimeError('找不到这个环境，请刷新。')
    if op=='edit':
        values=meta(req['name'],req['color'],req['note'],req.get('expected',''))
        if item['expected']!=values['expected']:item['check']={}
        item.update(values)
        save(items)
        return {'message':'已保存显示设置。'}
    if op in ('archive','unarchive'):
        if op=='archive':
            state=runtime.snapshot([item],metrics=False)['items'][item['id']]['state']
            allowed=('offline','ready') if item['kind']=='web' else ('stopped','missing')
            if state not in allowed: raise RuntimeError('请先停止该桌面或关闭专用网页，确认状态后再归档。')
        item['archived']=op=='archive'
        save(items)
        return {'message':'已移至归档，数据保留。' if item['archived'] else '已移回环境总览。'}
    if item['archived'] and op not in ('backup',):
        raise RuntimeError('请先从归档移回环境总览。')
    if op=='check':
        result=health(item)
        result['time']=now()
        item['check']=result
        save(items)
        return {'message':result['detail'],'check':result}
    if op=='launch': return {'message':runtime.launch(item)}
    if op=='stop':
        if item['kind']=='web':raise RuntimeError('请关闭专用 Edge 窗口。')
        return {'message':runtime.stop(item)}
    if op=='backup' and item['kind']!='web':
        import volumes
        dest=volumes.backup(item,req['directory'])
        return {'message':'已保存五个数据卷和校验清单。请妥善保管备份。','path':str(dest)}
    raise RuntimeError('不支持此操作。')

def main():
    try:
        request=json.loads(sys.stdin.buffer.read(65536).decode('utf-8-sig'))
        result=command(request)
        result['ok']=True
    except RuntimeError as e:
        result={'ok':False,'message':str(e)[:750]}
    except Exception as e:
        result={'ok':False,'message':'操作未完成，请检查本机服务、文件路径和权限。错误类型 '+type(e).__name__}
    print(json.dumps(result,ensure_ascii=True))

if __name__=='__main__': main()
