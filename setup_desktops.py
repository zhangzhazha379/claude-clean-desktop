"""Build from the bundled GoldCage sources. Never copy a live profile."""
from pathlib import Path
import json
import os
import shutil
import subprocess as sp
import sys
import tempfile

ROOT = Path(__file__).resolve().parent
UP = ROOT / 'upstream/goldcage'
sys.path.insert(0, str(ROOT / 'ClaudeManager/backend'))
import console
import provision as p

REGIONS = {'la': ('America/Los_Angeles','en_US.UTF-8','en_US:en'),
           'ny': ('America/New_York','en_US.UTF-8','en_US:en'),
           'tw': ('Asia/Taipei','zh_TW.UTF-8','zh_TW:zh:en')}
PORTS = ('3000','3001','3002','3003')


def write_new(path, value):
    if path.exists():
        if json.loads(path.read_text('utf-8-sig')) != value:
            raise RuntimeError(f'已有配置不同，未覆盖 {path.name}。请核实网络设置或目录。')
        return
    path.parent.mkdir(exist_ok=True,parents=True)
    with path.open('x',encoding='utf8',newline='\n') as f:
        json.dump(value,f,indent=2)


def gateways(network):
    if not isinstance(network,dict) or set(network)-set(PORTS):
        raise RuntimeError('代理设置应为桌面端口和 SOCKS5 端口的映射。')
    for key, port in network.items():
        tunnel = port=='wireguard' and key in ('3002','3003')
        if not tunnel and (type(port)!=int or not 1<=port<=65535):
            raise RuntimeError('代理端口无效。')
        path=p.gateway_file(key)
        config=json.loads((UP/'proxy/sing-box.json.example').read_text('utf8'))
        if tunnel:
            config['outbounds'][0]=dict(type='http', tag='upstream-proxy',
                                        server='host.docker.internal', server_port=18650+int(key)-3000)
        else:
            config['outbounds'][0]['server_port']=port
        marker=path.with_name(path.name+'.required')
        if not marker.exists():
            write_new(path,config)
            marker.touch()
        if not path.is_file():
            raise RuntimeError('代理文件缺失，已停止。')


def render():
    local=ROOT/'network/proxy.local.json'
    network=json.loads(local.read_text('utf-8-sig')) if local.exists() else {}
    if isinstance(network,dict) and 'wireguard' in network.values() and not (ROOT/'network/wireguard.local.json').is_file():
        raise RuntimeError('请先填写 network/wireguard.local.json。')
    gateways(network)
    images=set()
    for key in PORTS:
        item=console.base_item(key)
        config=p._config(item)
        images.add(config['services']['net']['image'])
        path=Path(item['folder'])/'compose.yaml'
        write_new(path,config)
        p._compose(item,'config','--quiet',error=f'{key} Compose 配置检查失败。')
        print(key,p.route(key),config['services']['desktop']['environment']['TZ'],flush=True)
    return images


def docker(*args):
    env={k:v for k,v in os.environ.items() if not k.upper().startswith(('DOCKER_','COMPOSE_'))}
    try:
        sp.run([p.CLI,'--host',p.ENDPOINT,*args],check=True,env=env)
    except sp.CalledProcessError as exc:
        if args[0] in ('build','pull'):
            raise RuntimeError('[E50] 镜像构建或下载失败。请查看上方报错及 docs/Troubleshooting.md 的 E50，修复后重试 Install.cmd。') from exc
        raise RuntimeError('[E33] Docker Compose 不可用，请核对 Docker Desktop 和 Linux 容器模式。') from exc


def build(images):
    # Generate replacement wallpapers in the temporary build context only.
    from PIL import Image, ImageDraw, ImageFont
    with tempfile.TemporaryDirectory() as work:
        context=Path(work)/'desktop'
        shutil.copytree(UP/'desktop',context)
        image=Image.new('RGB',(1920,1080),'#112033')
        draw=ImageDraw.Draw(image)
        for y in range(1080):
            draw.line((0,y,1919,y),fill=(15+y//90,30+y//60,50+y//45))
        font=Path(os.environ['WINDIR'])/'Fonts/segoeui.ttf'
        for y,text,size,color in [(835,'GoldCage',64,'#f6c469'),
                                  (920,'Copyright 2026 jidouqie  |  https://github.com/jidouqie',26,'#ebf1f8'),
                                  (964,'PolyForm Noncommercial License 1.0.0',22,'#a6bad2')]:
            draw.text((1800,y),text,anchor='ra',font=ImageFont.truetype(str(font),size),fill=color)
        for rel in ('local/share/notice','share/backgrounds/desktop'):
            folder=context/'root/usr'/rel
            folder.mkdir(parents=True,exist_ok=True)
            image.save(folder/'wallpaper.jpg',quality=93)
        print('[6/7] 构建 GoldCage 基础镜像。首次需要下载多个软件包，请保持网络连接。',flush=True)
        docker('build','-t','ccd-base:local',context)
    print('[7/7] 构建三套地区镜像并下载网关。',flush=True)
    build_regions()
    for image in sorted(images):
        docker('pull',image)


def build_regions():
    for name,(zone,locale,language) in REGIONS.items():
        docker('build','--build-arg','ZONE='+zone,'--build-arg','LOCALE='+locale,
               '--build-arg','LANGSET='+language,'-t','ccd-desktop:'+name,ROOT/'maintenance/region')


def main():
    os.chdir(ROOT)
    if sys.version_info[:2]!=(3,12) or sys.maxsize<2**32:
        raise RuntimeError('请安装 Python 3.12 x64。')
    import tkinter, win32gui, win32event, psutil, PIL.Image
    if not p.CLI.is_file() or not p.EDGE.is_file():
        raise RuntimeError('请先安装 Docker Desktop 和 Microsoft Edge，使用默认安装位置。')
    docker('compose','version')
    if p._docker('info','--format','{{.OSType}}').strip()!='linux':
        raise RuntimeError('请启用 Docker Desktop 的 Linux 引擎。')
    try:
        inventory=p._inventory()
        for key in PORTS:
            item=console.base_item(key)
            p._check(item,inventory,existing=(Path(item['folder'])/'INITIALIZED').is_file())
        images=render()
    except (RuntimeError,ValueError,OSError) as exc:
        raise RuntimeError(f'[E40] 桌面配置未通过检查。{exc}') from exc
    try:
        sp.run([os.environ['SystemRoot']+r'\System32\WindowsPowerShell\v1.0\powershell.exe',
                '-NoProfile','-ExecutionPolicy','Bypass','-File',ROOT/'ClaudeManager/src/Build.ps1'],check=True)
    except sp.CalledProcessError as exc:
        raise RuntimeError('[E41] 管理器编译失败。请从托盘退出管理器，检查 .NET Framework 4.8。') from exc
    build(images)
    (Path.home()/'Documents/ClaudeStudio').mkdir(parents=True,exist_ok=True)
    print('安装完成。请在管理器选择需要的桌面，首次打开时创建新卷。')
    os.startfile(str(ROOT/'ClaudeManager/ClaudeManager.exe'))


if __name__=='__main__':
    try:
        main()
    except (OSError,RuntimeError,ValueError,ImportError,sp.CalledProcessError) as err:
        print('安装未完成。',err,file=sys.stderr)
        sys.exit(1)
