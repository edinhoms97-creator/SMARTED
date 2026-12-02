#!/usr/bin/env python3
"""Validation edition over exact episodes-2: selection ownership + VAST-only policy.
No engine/tag/tracking/UI/provider/profile changes. AdMob retained behind guards.
"""
import ast,difflib,hashlib,io,json,re,struct,sys,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
from patch_vast_session_cleanup import strings

ROOT=Path(__file__).resolve().parent.parent
BASE_TAG='smartedtv-vast-episodios-2'
BASE_SHA='06a4986a77764c718b3f75c9bb198c3509c620fe7ddeef1b10bccec5d5c89ad9'
PREFIX='assets/addons/service.smarted.bootstrap/'
PYTHON=('smart_ads.py','selection_vast.py','ads_admob.py')
GATE='smartedtv/full/DeviceAdGate.smali'
NATIVE_METHODS={GATE:('allowed()Z','authorize(Landroid/content/Context;)Z'),
 'smartedtv/full/AppOpenActivity$1.smali':('onAdLoaded(Lcom/google/android/gms/ads/appopen/AppOpenAd;)V',),
 'smartedtv/full/PreRollActivity$1.smali':('onAdLoaded(Lcom/google/android/gms/ads/interstitial/InterstitialAd;)V',)}

def sha(data):return hashlib.sha256(data).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,a[:100]
 return s.replace(a,b,1)

def replace_function(s,name,text):
 node=next(n for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef) and n.name==name)
 lines=s.splitlines(True)
 return ''.join(lines[:node.lineno-1])+text+'\n'+''.join(lines[node.end_lineno:])

def python_source(name,source):
 if name=='smart_ads.py':
  result=replace_function(source,'motor_anuncio','''def motor_anuncio(agora=None):
    """TEMPORARY validation edition: VAST on every Android; no AdMob fallback.

    Hardware classification and the original AdMob integration remain intact.
    Do not consult the previous run's cached mobile engine for this edition.
    """
    return (MOTOR_VAST, 'validacao-vast-todos-android-sem-fallback')''')
  result=replace_function(result,'on_av_started','''def on_av_started(monitor):
    """Callbacks observe selections; ONLY the explicit resolver may create one.

    An old item may still be playing after a newer resolver has called begin.
    Reading CURRENT at callback entry does NOT make that callback its owner.
    Never promote an unknown/old item into a new selection or call _run here.
    All supported player_normal/playlist routes use the existing handoff.
    """
    import smart_ads
    if not smart_ads.usar_vast() or smart_ads.vip_ativo():
        return False
    import selection_vast as gate
    state = _current()
    if not state:
        return False
    token = state['item'].getProperty(OWNER)
    resume = (_params(state['route']) or {}).get('smarted_vast_resume', [''])[0]
    token = token or resume
    if not token or not gate.current(token):
        _log(monitor, 'stale-or-unowned-callback-ignored')
        return True  # fail open for the playing item; never cancel a resolver
    return True  # already owned by handoff, including automatic ad return''')
  allowed={'motor_anuncio','on_av_started'}
 elif name=='selection_vast.py':
  old="            return native(*args, **kwargs)"
  new="""            # Bind the native item to its resolver UUID while that resolver
            # still owns CURRENT. No device lookup/import or selection change.
            try:
                if args and hasattr(args[-1], 'setProperty'):
                    args[-1].setProperty('smarted.episode.vast.owner', token)
            except Exception:
                pass  # a metadata failure must not block original playback
            return native(*args, **kwargs)"""
  result=once(source,old,new);allowed={'handoff'}
 elif name=='ads_admob.py':
  result=once(source,'ENABLED = True','ENABLED = False');allowed=set()
 else:raise ValueError(name)
 compile(result,name,'exec')
 def frozen(text):
  tree=ast.parse(text)
  for node in ast.walk(tree):
   if isinstance(node,ast.FunctionDef) and node.name in allowed:node.body=[]
   if name=='ads_admob.py' and isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='ENABLED' for t in node.targets):node.value=ast.Constant(None)
  return ast.dump(tree,include_attributes=False)
 assert frozen(source)==frozen(result),'Unrelated Python edit '+name
 return result

def smali_method(source,signature):
 matches=list(re.finditer(r'(?ms)^\.method [^\n]* '+re.escape(signature)+r'\n.*?^\.end method',source))
 assert len(matches)==1,signature
 return matches[0]

def native_source(path,source):
 result=source
 for sig in NATIVE_METHODS[path]:
  match=smali_method(result,sig);method=match[0]
  line=re.search(r'(?m)^    \.(?:locals|registers) (\d+)\s*$',method);assert line and int(line[1])>=1
  if path==GATE:
   guard='\n    # TEMPORARY VAST-only policy; original implementation retained below.\n    const/4 v0, 0x0\n    return v0\n'
  else:
   guard='''
    # No late AdMob callback may display an ad in this validation edition.
    invoke-static {}, Lsmartedtv/full/DeviceAdGate;->allowed()Z
    move-result v0
    if-nez v0, :smarted_validation_original_callback
    return-void
    :smarted_validation_original_callback
'''
  patched=method[:line.end()]+guard+method[line.end():]
  result=result[:match.start()]+patched+result[match.end():]
 return result

def manifest_auto_init_off(data):
 pos=struct.unpack_from('<H',data,2)[0];names=None;found=False
 while pos<len(data):
  kind,header,size=struct.unpack_from('<HHI',data,pos);chunk=data[pos:pos+size]
  if kind==1:names=strings(chunk)
  if kind==0x102:
   start,step,count=struct.unpack_from('<HHH',chunk,24);attrs={}
   for i in range(count):
    off=16+start+i*step;ns,key,raw,sz,zero,typ,value=struct.unpack_from('<IIIHBBI',chunk,off);attrs[names[key]]=(typ,value)
   if 'name' in attrs and attrs['name'][0]==3 and names[attrs['name'][1]]=='com.google.android.gms.ads.MobileAdsInitProvider':
    assert attrs['enabled']==(0x12,0);found=True
  pos+=size
 assert found,'SDK auto-init must already be disabled, manifest must not change'


def audit(base,candidate,w):
 w=Path(w);out=w/'release';assert sha(Path(base).read_bytes())==BASE_SHA
 with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
  ai,bi=inventory(a),inventory(b);assert ai.keys()==bi.keys()
  dex=(w/'native-dex-name.txt').read_text().strip()
  changed=sorted(p for p in ai if ai[p]!=bi[p]);assert set(changed)=={PREFIX+n for n in PYTHON}|{dex},changed
  for n in PYTHON:assert b.read(PREFIX+n).decode()==python_source(n,a.read(PREFIX+n).decode())
  manifest_auto_init_off(b.read('AndroidManifest.xml'))
  # Ensure disabling speculative callbacks does not remove explicit provider
  # opportunities: all known installed resolver variants retain their hooks.
  from patch_brazuca_resolver import unpack
  providers=[]
  manifest=json.loads(b.read(PREFIX+'selection-providers.json'))
  with zipfile.ZipFile(io.BytesIO(b.read(PREFIX+'selection-providers.zip'))) as bundle:
   for original,patched in manifest.items():
    raw=bundle.read(original+'.py');assert sha(raw)==patched
    source=unpack(raw.decode())[0]
    owners={n.name:n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
    counts={}
    for name,minimum in (('player_normal',6),('playlist',3)):
     count=sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and isinstance(n.func.value,ast.Name) and n.func.value.id=='_smarted_selection_vast' and n.func.attr=='handoff' for n in ast.walk(owners[name]))
     assert count>=minimum,(original,name,count)
     counts[name]=count
    providers.append({'original_sha256':original,'installed_sha256':patched,'explicit_handoffs':counts})
  (out/'provider-hook-preservation.json').write_text(json.dumps(providers,indent=2))
  for n in PYTHON:(out/(n+'.diff')).write_text(''.join(difflib.unified_diff(a.read(PREFIX+n).decode().splitlines(True),b.read(PREFIX+n).decode().splitlines(True),fromfile='base/'+n,tofile='candidate/'+n)))
  report={'base_tag':BASE_TAG,'base_sha256':BASE_SHA,'apk_sha256':sha(Path(candidate).read_bytes()),'changed':changed,'added':[],'removed':[],'preserved_entries':sum(ai[p]==bi[p] for p in ai),'engine_tag_tracking_watchdogs_ui_profile_provider_vip_admob_ids_unchanged':True,'manifest_resources_libraries_unchanged':True,'physical_installation_tested':False,'physical_ad_playback_tested':False}
  # Everything outside the four exact paths is already exhaustively equal.
  assert ai['AndroidManifest.xml']==bi['AndroidManifest.xml'] and ai['resources.arsc']==bi['resources.arsc']
 (out/'preservation.json').write_text(json.dumps(report,indent=2))
 print('::notice title=All Android VAST preservation::'+json.dumps(report))
 return report

if __name__=='__main__':
 mode,base,work=sys.argv[1:];w=Path(work);out=w/'release';out.mkdir(parents=True,exist_ok=True)
 assert sha(Path(base).read_bytes())==BASE_SHA
 if mode=='prepare':
  with zipfile.ZipFile(base) as z:
   for n in PYTHON:
    f=w/'payload'/PREFIX/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(python_source(n,z.read(PREFIX+n).decode()))
  for p in NATIVE_METHODS:
   f=w/'smali'/p;old=f.read_text();new=native_source(p,old);f.write_text(new)
   (out/(Path(p).name.replace('$','.')+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='base/'+p,tofile='candidate/'+p)))
 elif mode=='package':
  payload={str(p.relative_to(w/'payload')):p.read_bytes() for p in (w/'payload').rglob('*') if p.is_file()}
  payload[(w/'native-dex-name.txt').read_text().strip()]=(w/'patched.dex').read_bytes()
  with zipfile.ZipFile(base) as src,zipfile.ZipFile(w/'unsigned.apk','w') as dst:
   dst.comment=src.comment
   for info in src.infolist():
    if not SIGNATURE.fullmatch(info.filename):dst.writestr(info,payload.pop(info.filename,src.read(info.filename)))
  assert not payload
 elif mode=='audit':audit(base,out/'SMARTEDTV-universal.apk',w)
 else:raise ValueError(mode)
