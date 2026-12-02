#!/usr/bin/env python3
"""Read actual Kodi/Brazuca directories. No generated catalog, media or ad calls."""
import hashlib,json,subprocess,time,zipfile
from pathlib import Path
from urllib.parse import urlencode
from kodi_lab_rpc import request

ID='plugin.video.BrazucaPlay.Matrix'
PROFILE='/storage/emulated/0/Android/data/smartedtv.full/files/.kodi'


def run_diagnostic(adb,evidence,apk):
 out=Path(evidence)/'home-catalog';out.mkdir(parents=True,exist_ok=True)
 report=dict(apk_sha256=hashlib.sha256(Path(apk).read_bytes()).hexdigest(),kind='real Kodi JSON-RPC directory reads; no catalog fixtures, playback or ad calls',rows=[],status='running')
 def save():
  (out/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
 def cmd(*args,timeout=25):
  try:
   r=subprocess.run([adb,'-s','emulator-5554',*args],capture_output=True,timeout=timeout);return r.returncode,r.stdout
  except subprocess.TimeoutExpired:return None,b'timeout'
 def capture(name):
  for filename,args in (('screen.png',('exec-out','screencap','-p')),('kodi.log',('exec-out','cat',PROFILE+'/temp/kodi.log'))):
   _,raw=cmd(*args);(out/(name+'-'+filename)).write_bytes(raw)
  state=request('GUI.GetProperties',{'properties':['currentwindow','currentcontrol']},timeout=5);report.setdefault('gui',{})[name]=state;save();return state
 def listing(label,url,timeout=25):
  start=time.monotonic();r=request('Files.GetDirectory',{'directory':url,'media':'video','properties':['title','thumbnail','fanart','plot','art']},timeout=timeout)
  (out/(label+'.json')).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
  files=r.get('result',{}).get('files',[])
  row=dict(label=label,seconds=round(time.monotonic()-start,2),files=len(files),titles=[f.get('label','') for f in files[:4]],art=sum(bool(f.get('thumbnail') or f.get('fanart')) for f in files),error=r.get('error'),transport_error=r.get('transport_error'))
  report['rows'].append(row);save();print('Real Kodi catalog result: '+json.dumps(row),flush=True)
  return files
 def route(mode,url):return 'plugin://'+ID+'/?'+urlencode(dict(mode=mode,url=url,name='',iconimage='',fanart='',description=''))
 try:
  cmd('root');cmd('wait-for-device');cmd('forward','tcp:19090','tcp:9090')
  report['ping']=request('JSONRPC.Ping',timeout=5);capture('initial')
  report['addon']=request('Addons.GetAddonDetails',{'addonid':ID,'properties':['path','enabled','version']},timeout=5);save()
  if report['ping'].get('result')!='pong':raise RuntimeError('native RPC unavailable')
  # No generic Back/tap or forced VIP flag: observe the current entry state.
  folders=listing('movies-menu',route(27,'#filmes_menu'))
  if folders:
   launch=next((f['file'] for f in folders if 'LANÇAMENTOS' in f.get('label','').upper()),None)
   if launch:listing('movies-content',launch,120)
  capture('after-movies')
  # If an update prompt is ACTUALLY visible, Back dismisses that prompt only.
  gui=report['gui']['after-movies'].get('result',{});window=str(gui.get('currentwindow',{}).get('label','')).lower()
  if window in ('yes/no dialog','yesnodialog','yes / no dialog'):
   report['dismiss_observed_update_dialog']=request('Input.Back',timeout=5);time.sleep(2)
  for name,mode,url in (('series',27,'#series_menu'),('novelas',25,'#novelas_menu'),('animes',22,'#animes_menu'),('desenhos',28,'#desenhos_menu'),('live',21,'#menu_canais')):
   items=listing(name+'-menu',route(mode,url),35)
   if items and name!='live':
    # Real route supplied by Brazuca, never construct a media/item fixture.
    folders=[f for f in items if f.get('filetype')=='directory' and 'PESQUIS' not in f.get('label','').upper() and f.get('file')]
    if folders:listing(name+'-content',folders[0]['file'],45)
   capture('after-'+name)
  listing('favorites-native',route(15,''),20)
  listing('home-movies','plugin://plugin.video.smarted/?route=recent-movies',35)
  listing('home-series','plugin://plugin.video.smarted/?route=recent-series',35)
  report['status']='all-category-native-reads-nonempty' if all(any(r['label']==name+'-content' and r['files'] for r in report['rows']) for name in ('movies','series','novelas','animes','desenhos')) and any(r['label']=='live-menu' and r['files'] for r in report['rows']) else 'real-native-catalog-incomplete-see-rows'
 except Exception as error:report.update(status='blocked',error=type(error).__name__+': '+str(error))
 finally:
  capture('final')
  report['runtime_inventory']={}
  for root in (PROFILE+'/addons', '/data/user/0/smartedtv.full/cache/apk/assets/addons'):
   _,raw=cmd('shell','sha256sum',root+'/'+ID+'/default.py',root+'/plugin.video.smarted/catalogue.py',root+'/plugin.video.smarted/default.py')
   report['runtime_inventory'][root]=raw.decode(errors='replace')
  _,raw=cmd('exec-out','cat',PROFILE+'/temp/kodi.log')
  lines=raw.decode(errors='replace').splitlines()
  report['catalog_log_tail']=[line for line in lines if any(s in line.lower() for s in ('error','exception','brazuca','check update','plugin.video.smarted','traceback'))][-100:]
  report['startup_milestones']=[line for line in lines if '[service.smarted.bootstrap]' in line and any(s in line.lower() for s in ('pronto','perfil incompleto','startup:','restaurado','resultado:'))]
  _,raw=cmd('exec-out','cat',PROFILE.rsplit('/',1)[0]+'/smarted-seed.log')
  report['native_seed_log']=raw.decode(errors='replace')[-3000:]
  _,raw=cmd('logcat','-d','-s','SmartAds:I')
  report['native_seed_events']=[line for line in raw.decode(errors='replace').splitlines() if 'SeedBase:' in line]
  save()
  import base64,gzip
  blob=base64.b64encode(gzip.compress(json.dumps(report).encode())).decode()
  for i in range(0,len(blob),3700):print('::notice title=Native Home catalog evidence chunk::'+json.dumps(dict(part=i//3700,total=(len(blob)+3699)//3700,data=blob[i:i+3700])),flush=True)
  print('::notice title=Native Home catalog diagnostic summary::'+json.dumps({k:v for k,v in report.items() if k not in ('catalog_log_tail','gui')}),flush=True)
 return report
