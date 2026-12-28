"""Opt-in HTTPS probes only. Never start an inactive desktop as a side effect."""
import contextlib
import http.client
import importlib.util
import ipaddress
from pathlib import Path
import subprocess as sp
import time
from concurrent.futures import ThreadPoolExecutor
import runtime

TARGETS=(('Cloudflare','1.1.1.1','/cdn-cgi/trace'),('ipify','api.ipify.org','/'))
def parse(data,name):
    text=data.decode('ascii','replace').strip()
    if name=='ipify':
        ip,loc=text,''
    else:
        fields=dict(s.split('=',1) for s in text.splitlines() if '=' in s)
        ip,loc=fields.get('ip',''),fields.get('loc','')
    addr=ipaddress.ip_address(ip)
    if not addr.is_global or addr.is_multicast:raise ValueError()
    return str(addr),loc if len(loc)==2 and loc.isalpha() else ''

def probe(target,item,port=None):
    name,host,path=target
    try:
        if port is not None:
            conn=http.client.HTTPSConnection('127.0.0.1',port,timeout=10)
            conn.set_tunnel(host,443)
            start=time.monotonic()
            try:
                conn.request('GET',path)
                reply=conn.getresponse()
                if reply.status!=200:raise ValueError()
                data=reply.read(4096)
                seconds=time.monotonic()-start
            finally: conn.close()
        else:
            result=sp.run([str(runtime.DOCKER),'exec','-u','abc',item['project']+'-desktop-1',
                    'curl','-q','-fsS','--max-time','12','-w',r'\n%{time_total}',
                    'https://'+host+path],capture_output=True,timeout=16,env=runtime.docker_env(),
                    stdin=sp.DEVNULL,creationflags=sp.CREATE_NO_WINDOW)
            if result.returncode:raise ValueError()
            data,elapsed=result.stdout.strip().rsplit(b'\n',1)
            seconds=float(elapsed)
        ip,loc=parse(data,name)
        return (ip,loc,round(seconds*1000))
    except (OSError,ValueError,http.client.HTTPException,sp.TimeoutExpired):
        return None

def check(item):
    expected=item.get('expected','')
    if item['kind']=='web':
        raise RuntimeError('请在独立网页窗口内检查网络。')
    if runtime.snapshot([item])['items'][item['id']]['state']!='running':
        raise RuntimeError('请先打开桌面。')
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda t:probe(t,item,None),TARGETS))
    ips=sorted({r[0] for r in results if r})
    loc=next((r[1] for r in results if r and r[1]),'')
    ms=[r[2] for r in results if r]
    detail='  ·  '.join(t[0]+'   '+(r[0]+'  '+str(r[2])+' ms' if r else '无结果') for t,r in zip(TARGETS,results))
    if not ips: msg='两项检测都没有返回有效地址'
    elif len(ips)>1: msg='两个服务返回的地址不同'
    elif expected and ips[0]!=expected: msg='与比对地址 '+expected+' 不同'
    elif len(ms)<2:msg='仅一项成功，请稍后复测'
    else: msg='两个服务结果一致'+('，符合比对地址' if expected else '')
    good=len(ips)==1 and len(ms)==2 and (not expected or ips[0]==expected)
    return dict(ok=good,ip=' / '.join(ips),region=loc,
                latency=(str(round(sum(ms)/len(ms)))+' ms') if ms else '',
                detail=msg+'。\n'+detail)
