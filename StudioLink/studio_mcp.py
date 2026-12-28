import sys,os,socket,json,pathlib,threading,stat
base=pathlib.Path('/tmp/gc-studio-'+str(getattr(os,'getuid',lambda:0)()))
sock=str(base/'channel')
def line(x):return json.dumps(x,ensure_ascii=False,separators=(',',':')).encode()+b'\n'
def broker():
 os.umask(0o077)
 base.mkdir(mode=0o700,exist_ok=True)
 b=base.lstat()
 assert stat.S_ISDIR(b.st_mode) and b.st_uid==os.getuid() and b.st_mode&0o077==0
 s=socket.socket(socket.AF_UNIX)
 try:os.unlink(sock)
 except FileNotFoundError:pass
 s.bind(sock);s.listen(8);s.settimeout(1)
 print('READY',flush=True)
 import select
 while True:
  if select.select([sys.stdin],[],[],0)[0]:break
  try:c,_=s.accept()
  except socket.timeout:continue
  with c:
   c.settimeout(4)
   try:
    data=c.makefile('rb').readline(16000)
    if not data.endswith(b'\n'):continue
    req=json.loads(data)
    if not isinstance(req,dict):continue
    sys.stdout.buffer.write(line(req));sys.stdout.flush()
    reply=sys.stdin.buffer.readline()
    if not reply:break
    c.sendall(reply)
   except (ValueError,OSError):pass
def rpc(data):
 with socket.socket(socket.AF_UNIX) as s:
  s.settimeout(50);s.connect(sock);s.sendall(line(data))
  return json.loads(s.makefile('rb').readline(6000000))
def tool(name,desc,props={},req=()):
 return dict(name=name,description=desc,inputSchema=dict(type='object',properties={k:({'type':v} if isinstance(v,str) else {'type':'string','enum':v}) for k,v in props.items()},required=list(req),additionalProperties=False))
apps=['Jianying','Photoshop','Premiere']
tools=[
tool('studio_status','Check the Windows bridge, permitted media roots and running editors.'),
tool('media_list','List media and subdirectories within approved Windows roots. Use full Windows paths. Offset defaults to 0.',dict(path='string',offset='integer'),['path']),
tool('media_info','Inspect one local media file with FFprobe.',dict(path='string'),['path']),
tool('media_frame','Read one JPEG preview from a local video or picture. Only for user-requested content. Never share sensitive material without authorization.',dict(path='string',seconds='number'),['path']),
tool('editor_open','Launch or focus an approved Windows editor. Optionally open one approved media path with Photoshop or Premiere. For Jianying use jianying_import.',dict(app=apps,path='string'),['app']),
tool('editor_view','Get current visible foreground editor screenshot and view ID. May contain private information.',dict(app=apps),['app']),
tool('editor_mouse','One action in a foreground editor. Coordinates in most recent screenshot. Call editor_view again after each action. Avoid deleting, publishing or overwriting without user approval.',dict(view='string',action=['click','double','drag'],x='integer',y='integer',end_x='integer',end_y='integer'),['view','action','x','y']),
tool('editor_key','One editing shortcut, only in the last viewed editor. Never send shell commands.',dict(view='string',key=['play','undo','redo','split','save','escape','left','right','zoom_in','zoom_out']),['view','key']),
tool('jianying_import','Drop one media file onto the Jianying media panel at the given screenshot coordinates. Requires an open project and a current view.',dict(view='string',path='string',x='integer',y='integer'),['view','path','x','y'])]
def main():
 for raw in sys.stdin.buffer:
  try:
   j=json.loads(raw)
   if 'id' not in j:continue
   m=j.get('method');p=j.get('params',{})
   if m=='initialize':
    ver=p.get('protocolVersion')
    result={'protocolVersion':ver if ver in ('2024-11-05','2025-03-26','2025-06-18','2025-11-25') else '2025-06-18','capabilities':{'tools':{}},'serverInfo':{'name':'windows-studio','version':'1.0.0'}}
   elif m=='tools/list':result={'tools':tools}
   elif m=='tools/call':
    try:result=rpc({'name':p['name'],'args':p.get('arguments',{})})
    except Exception:result={'isError':True,'content':[{'type':'text','text':'Windows bridge offline. Open Windows Studio on the Windows desktop.'}]}
   elif m=='ping':result={}
   else:
    sys.stdout.buffer.write(line({'jsonrpc':'2.0','id':j['id'],'error':{'code':-32601,'message':'Unknown method'}}));sys.stdout.flush();continue
   sys.stdout.buffer.write(line({'jsonrpc':'2.0','id':j['id'],'result':result}));sys.stdout.flush()
  except Exception as e:print(type(e).__name__,file=sys.stderr)
if __name__=='__main__':
 if '--broker' in sys.argv:broker()
 else:main()

