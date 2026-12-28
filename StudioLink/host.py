from pathlib import Path
import ctypes as ct,os,sys,time,json,subprocess as sp,threading,queue,base64,io,secrets,math,struct
import win32gui as wg,win32con as wc,win32api as wa,win32process as wp,psutil
from PIL import ImageGrab,Image
from studio_mcp import tools,line
ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
P=Path
home=P.home()
jy=home/'AppData/Local/JianyingPro/Apps'
apps={'Jianying':jy/'JianyingPro.exe','Photoshop':P(r'C:\Program Files\Adobe\Adobe Photoshop 2024\Photoshop.exe'),'Premiere':P(r'C:\Program Files\Adobe\Adobe Premiere Pro 2024\Adobe Premiere Pro.exe')}
docker=r'C:\Program Files\Docker\Docker\resources\bin\docker.exe'
import shutil
binpath=P(shutil.which('ffmpeg.exe') or r'C:\Program Files\ffmpeg\bin\ffmpeg.exe').parent
roots=[home/'Documents/ClaudeStudio']
media=set('.mp4 .mov .m4v .avi .mkv .webm .mpg .mxf .mts .m2ts .jpg .jpeg .png .tif .tiff .webp .bmp .heic .wav .mp3 .flac .aac .m4a .ogg .aiff'.split())
def require(ok,msg='Operation outside allowed scope'):
 if not ok:raise ValueError(msg)
def allowed(raw,folder=False):
 p=P(raw)
 require(p.drive.upper() == home.drive.upper() and p.is_absolute() and ':' not in str(p)[2:] and '..' not in p.parts and not any(i.startswith(('.','$')) or i.lower()=='system volume information' for i in p.parts))
 require(any(p.is_relative_to(r) for r in roots))
 for part in [p,*p.parents]:
  require(not part.is_symlink() and not part.is_junction())
 p=p.resolve(strict=True)
 require(any(p.is_relative_to(r) for r in roots))
 require(p.is_dir() if folder else p.is_file() and p.suffix.lower() in media)
 return p
def windows():
 out={};scores={}
 def add(h,_):
  if not wg.IsWindowVisible(h):return
  try:
   if 'tooltip' in wg.GetClassName(h).lower():return
   x,y,r,b=wg.GetWindowPlacement(h)[4] if wg.IsIconic(h) else wg.GetWindowRect(h)
   if r-x<300 or b-y<200:return
   score=(wg.GetWindow(h,wc.GW_OWNER)==0,h==wg.GetForegroundWindow(),(r-x)*(b-y))
   pid=wp.GetWindowThreadProcessId(h)[1];exe=P(psutil.Process(pid).exe())
   for k,v in apps.items():
    if exe==v or (k=='Jianying' and exe.name.lower()=='jianyingpro.exe' and exe.parent.parent==jy and all(s.isdigit() for s in exe.parent.name.split('.'))):
     if score>scores.get(k,()):out[k]=h;scores[k]=score
  except Exception:pass
 wg.EnumWindows(add,None);return out
def jpeg(im):
 im.thumbnail((1440,1000));b=io.BytesIO();im.convert('RGB').save(b,'JPEG',quality=83)
 return {'type':'image','mimeType':'image/jpeg','data':base64.b64encode(b.getvalue()).decode()}
def text(x):return {'type':'text','text':json.dumps(x,ensure_ascii=False)}
def bounds(h):
 l,t,r,b=wg.GetClientRect(h)
 return (*wg.ClientToScreen(h,(l,t)),*wg.ClientToScreen(h,(r,b)))
def foreground(h,app):
 require(h and h==wg.GetForegroundWindow() and windows().get(app)==h and not wg.IsIconic(h),'Focus the requested editor first')
def drop(h,path,x,y):
 k=ct.windll.kernel32;k.GlobalAlloc.restype=k.GlobalLock.restype=ct.c_void_p
 data=struct.pack('<IiiII',20,x,y,0,1)+(str(path)+'\0\0').encode('utf-16-le')
 ptr=ct.c_void_p(k.GlobalAlloc(0x42,len(data)));require(ptr.value)
 dst=k.GlobalLock(ptr);require(dst);ct.memmove(dst,data,len(data));k.GlobalUnlock(ptr)
 try:wg.PostMessage(h,wc.WM_DROPFILES,ptr.value,0)
 except Exception:k.GlobalFree(ptr);raise
view=None
enabled=threading.Event();stop=threading.Event();updates=queue.Queue()
def dispatch(name,a):
 global view
 require(enabled.is_set(),'Windows session paused')
 schema=next(t['inputSchema'] for t in tools if t['name']==name)
 require(isinstance(a,dict) and set(schema['required'])<=set(a)<=set(schema['properties']))
 for key,v in a.items():
  spec=schema['properties'][key]
  require((type(v)==str and len(v)<2048 and v in spec.get('enum',[v])) if spec['type']=='string' else type(v)==int or (spec['type']=='number' and type(v)==float and math.isfinite(v)))
 if name=='studio_status':return [text(dict(editors=list(windows()),available=[k for k,v in apps.items() if v.is_file()],roots=[str(r) for r in roots if r.exists()],mode='read-only media, foreground editors only'))]
 if name=='media_list':
  path=allowed(a['path'],True);off=a.get('offset',0);require(0<=off<=100000)
  items=[]
  for e in os.scandir(path):
   if e.name.startswith(('.','$')) or e.name.lower()=='system volume information' or e.is_symlink() or e.is_junction():continue
   if e.is_dir() or P(e.name).suffix.lower() in media:items.append(e.name+('/' if e.is_dir() else ''))
  return [text(dict(total=len(items),items=sorted(items)[off:off+80]))]
 if name in ['media_info','media_frame']:
  p=allowed(a['path']);info=name=='media_info';sec=float(a.get('seconds',0));require(0<=sec<86400)
  cmd=[str(binpath/('ffprobe.exe' if info else 'ffmpeg.exe')),'-v','error','-protocol_whitelist','file','-format_whitelist','mov,matroska,webm,avi,mxf,mpeg,mpegts,wav,mp3,flac,aac,ogg,image2,jpeg_pipe,png_pipe,webp_pipe,bmp_pipe,tiff_pipe,mov,mp4,m4a,3gp,3g2,mj2']
  cmd+=['-show_entries','format=duration,size:stream=codec_name,width,height,r_frame_rate,sample_rate','-of','json',str(p)] if info else ['-nostdin','-ss',str(sec),'-i',str(p),'-frames:v','1','-vf','scale=960:-2','-f','image2pipe','-c:v','mjpeg','pipe:1']
  r=sp.run(cmd,capture_output=True,timeout=22,creationflags=sp.CREATE_NO_WINDOW)
  require(not r.returncode and r.stdout,'Cannot decode this media file or frame')
  return [text(json.loads(r.stdout)) if info else jpeg(Image.open(io.BytesIO(r.stdout)))]
 if name in ('editor_open','editor_view'):
  app=a['app'];h=windows().get(app)
  if name=='editor_open':
   view=None
   if a.get('path') or not h:
    require(app!='Jianying' or not a.get('path'),'Use jianying_import instead')
    sp.Popen([str(apps[app])]+([str(allowed(a['path']))] if a.get('path') else []),cwd=apps[app].parent,stdin=sp.DEVNULL)
    return [text('Launch requested')]
   if wg.IsIconic(h):wg.ShowWindow(h,wc.SW_RESTORE)
   try:wg.SetForegroundWindow(h)
   except Exception:pass
   for _ in range(18):
    if wg.GetForegroundWindow()==h:break
    time.sleep(.05)
   require(wg.GetForegroundWindow()==h,'Windows blocked focus. Please bring the editor to the foreground.')
   return [text('Editor focused')]
  foreground(h,app);box=bounds(h)
  require(box[0]>=wa.GetSystemMetrics(76) and box[1]>=wa.GetSystemMetrics(77) and box[2]-box[0]<=8192 and box[3]-box[1]<=5000)
  im=ImageGrab.grab(bbox=box,all_screens=True);foreground(h,app)
  img=jpeg(im);token=secrets.token_hex(12)
  view=(token,h,app,box,im.size,time.monotonic())
  return [text(dict(view=token,width=im.width,height=im.height,expires_seconds=90)),img]
 require(view and view[0]==a['view'],'Call editor_view first')
 _,h,app,box,(w,b),stamp=view;view=None
 foreground(h,app);require(bounds(h)==box and time.monotonic()-stamp<90 and enabled.is_set(),'View expired')
 require(not any(wa.GetAsyncKeyState(i)&0x8000 for i in (16,17,18,91,92,1,2)),'Release keyboard and mouse')
 if name=='editor_key':
  ctrl,key={'play':(0,32),'undo':(1,90),'redo':(1,89),'split':(1,66),'save':(1,83),'escape':(0,27),'left':(0,37),'right':(0,39),'zoom_in':(1,187),'zoom_out':(1,189)}[a['key']]
  if ctrl:wa.keybd_event(17,0,0,0)
  try:wa.keybd_event(key,0,0,0);wa.keybd_event(key,0,2,0)
  finally:
   if ctrl:wa.keybd_event(17,0,2,0)
 else:
  def point(x,y):
   require(0<=x<w and 0<=y<b)
   pos=(box[0]+int(x*(box[2]-box[0])/w),box[1]+int(y*(box[3]-box[1])/b))
   require(ct.windll.user32.GetAncestor(wg.WindowFromPoint(pos),2)==h,'Target is covered')
   return pos
  pos=point(a['x'],a['y'])
  if name=='jianying_import':
   require(app=='Jianying');p=allowed(a['path']);foreground(h,app);drop(h,p,*wg.ScreenToClient(h,pos))
   return [text('Drop requested. Verify in the media panel before continuing.')]
  action=a['action'];end=point(a['end_x'],a['end_y']) if action=='drag' else pos
  for _ in range(2 if action=='double' else 1):
   foreground(h,app);wa.SetCursorPos(pos);time.sleep(.04);require(enabled.is_set() and wa.GetCursorPos()==pos);foreground(h,app)
   wa.mouse_event(2,0,0,0,0)
   try:
    if action=='drag':
     for i in range(1,21):
      require(wg.GetForegroundWindow()==h and enabled.is_set());wa.SetCursorPos(tuple(int(p+(q-p)*i/20) for p,q in zip(pos,end)));time.sleep(.02)
   finally:wa.mouse_event(4,0,0,0,0)
 return [text('Input sent. Verify with editor_view.')]
