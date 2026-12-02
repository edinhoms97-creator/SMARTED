#!/usr/bin/env python3
"""Read real directories, optionally test original favorites on disposable AVD only.
No generated catalog, media fixtures, VAST calls or player invocations.
"""
import hashlib,json,subprocess,time,zipfile,os,re
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
from kodi_lab_rpc import request

ID='plugin.video.BrazucaPlay.Matrix'
PROFILE='/storage/emulated/0/Android/data/smartedtv.full/files/.kodi'


def inspect_runtime_provider(returncode,raw,payloads):
 if returncode!=0:
  return {'read_status':'unavailable','adb_returncode':returncode,'reason':'ADB provider read failed or timed out; hook state unknown'}
 result={'read_status':'ok','provider_sha256':hashlib.sha256(raw).hexdigest(),'matches_hash_pinned_migrated_payload':hashlib.sha256(raw).hexdigest() in payloads.values()}
 try:
  import ast
  from patch_brazuca_resolver import unpack
  decoded,_=unpack(raw.decode())
  result['handoffs']=decoded.count('_smarted_selection_vast.handoff(')
  result['update_persistence']='_smarted_update_vast.install_provider()' in decoded
  tree=ast.parse(decoded)
  result['version']=next(n.value.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='versao' for t in n.targets))
 except Exception as error:result['inspection_error']=type(error).__name__+': '+str(error)
 return result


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
  if os.environ.get('ANDROID_HOME_WARM_CATALOG')=='true':
   # Retry the same real routes after the ORIGINAL self-updater/boot settles.
   # Earlier client timeouts are retained; a late reply is never a prior PASS.
   sample=[]
   for name,mode,url in (('movies',27,'#filmes_menu'),('series',27,'#series_menu'),('novelas',25,'#novelas_menu'),('animes',22,'#animes_menu'),('desenhos',28,'#desenhos_menu'),('live',21,'#menu_canais')):
    entries=listing('warm-'+name+'-menu',route(mode,url),90)
    def rank(item):
     label=re.sub(r'\[[^]]*\]','',item.get('label','')).lower()
     if any(k in label for k in ('pesquis','busca','config','adult')):return 99
     return 0 if any(k in label for k in ('lançamento','todos','todas')) else 1
    folders=sorted((f for f in entries if f.get('filetype')=='directory' and f.get('file') and rank(f)<99),key=rank)
    if folders:
     actual=listing('warm-'+name+'-content',folders[0]['file'],120)
     if name=='movies':sample=actual
   home_movies=listing('warm-home-movies','plugin://plugin.video.smarted/?route=recent-movies',90)
   listing('warm-home-series','plugin://plugin.video.smarted/?route=recent-series',90)
   if not sample:sample=home_movies
   if os.environ.get('ANDROID_HOME_FAVORITES_ROUNDTRIP')=='true':
    report['favorites_roundtrip']={'status':'not-run-no-real-provider-route-discovered'};save()
   if os.environ.get('ANDROID_HOME_FAVORITES_ROUNDTRIP')=='true' and sample:
    # ONLY this disposable emulator: use a discovered real item's original
    # native add/remove routes. No fabricated favorite, media or direct write.
    item=next((f for f in sample if f.get('file') and 'mode=' in f['file']),None)
    favpath=PROFILE+'/userdata/addon_data/'+ID+'/favorites.dat'
    _,before=cmd('exec-out','cat',favpath)
    if item:
     values={k:v[0] for k,v in parse_qs(urlsplit(item['file']).query,keep_blank_values=True).items()}
     values.update(fav_mode=values.get('mode','0'),mode='13',subtitle=values.get('subtitle',''))
     title=values.get('name','');result=dict(status='attempted',real_item_title=title,before_sha256=hashlib.sha256(before).hexdigest())
     # Do not add a duplicate or mutate a seeded nonempty favorites collection.
     try:existing=json.loads(before)
     except Exception:existing={}
     if existing:result.update(status='not-run-existing-favorites-preserved')
     else:
      result['add_ack']=request('Addons.ExecuteAddon',{'addonid':ID,'params':values,'wait':False},timeout=10)
      current=b''
      for _ in range(20):
       _,current=cmd('exec-out','cat',favpath)
       if title.encode() in current or title.replace('ç','\\u00e7').encode() in current:break
       try:
        data=json.loads(current)
        if any(any(row[0]==title for row in rows) for rows in data.values()):break
       except Exception:pass
       time.sleep(1)
      try:
       data=json.loads(current);added=any(any(row[0]==title for row in rows) for rows in data.values())
      except Exception:added=False
      result['native_file_add_verified']=added
      if added:
       listed=listing('favorites-after-native-add',route(15,''),45)
       result['native_list_count']=len(listed)
       values['mode']='14';result['remove_ack']=request('Addons.ExecuteAddon',{'addonid':ID,'params':values,'wait':False},timeout=10)
       removed=False
       for _ in range(20):
        _,rawfav=cmd('exec-out','cat',favpath)
        try:
         data=json.loads(rawfav);removed=not any(any(row[0]==title for row in rows) for rows in data.values())
        except Exception:pass
        if removed:break
        time.sleep(1)
       result['native_file_remove_verified']=removed
       result['status']='real-native-add-list-remove-pass' if removed and listed else 'incomplete-see-native-evidence'
      else:result['status']='native-add-not-confirmed'
     report['favorites_roundtrip']=result;save()
  prefix='warm-' if os.environ.get('ANDROID_HOME_WARM_CATALOG')=='true' else ''
  passed=all(any(r['label']==prefix+name+'-content' and r['files'] for r in report['rows']) for name in ('movies','series','novelas','animes','desenhos'))
  live_label=prefix+'live-content' if prefix else 'live-menu'
  passed=passed and any(r['label']==live_label and r['files'] for r in report['rows'])
  report['status']='all-category-native-content-reads-nonempty' if passed else 'real-native-catalog-incomplete-see-rows'
 except Exception as error:report.update(status='blocked',error=type(error).__name__+': '+str(error))
 finally:
  capture('final')
  report['runtime_inventory']={}
  for root in (PROFILE+'/addons', '/data/user/0/smartedtv.full/cache/apk/assets/addons'):
   _,raw=cmd('shell','sha256sum',root+'/'+ID+'/default.py',root+'/plugin.video.smarted/catalogue.py',root+'/plugin.video.smarted/default.py')
   report['runtime_inventory'][root]=raw.decode(errors='replace')
  provider_code,provider_raw=cmd('exec-out','cat',PROFILE+'/addons/'+ID+'/default.py')
  if provider_code==0:(out/'runtime-default.py').write_bytes(provider_raw)
  with zipfile.ZipFile(apk) as archive:
   payloads=json.loads(archive.read('assets/addons/service.smarted.bootstrap/selection-providers.json'))
  report['runtime_vast_hooks']=inspect_runtime_provider(provider_code,provider_raw,payloads)
  if provider_code!=0:
   report['status']='blocked-native-provider-read-unavailable'
   report['environment_error']='ADB provider read failed or timed out; native hook state unknown'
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
