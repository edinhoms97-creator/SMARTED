#!/usr/bin/env python3
"""Exact validated APK -> restore ONLY original mobile AdMob provider policy."""
import ast,difflib,json,re,sys,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
from patch_vast_all_android import sha,once,replace_function,smali_method,manifest_auto_init_off

BASE_TAG='smartedtv-vast-todos-validacao-1'
BASE_SHA='18bcef798a3cc1bfc01653985126f4e6eee7fa7be6eab74856859fb631256bf6'
PREFIX='assets/addons/service.smarted.bootstrap/'
GATE='smartedtv/full/DeviceAdGate.smali'
METHODS=('allowed()Z','authorize(Landroid/content/Context;)Z')
PYTHON=('smart_ads.py','ads_admob.py')
ORIGINAL_POLICY='''def motor_anuncio(agora=None):
    """One exclusive device route per Kodi run, shared by all interpreters."""
    import selection_vast
    with selection_vast._identity():
        window = selection_vast._window()
        key = 'smarted.ads.device.engine'
        cached = window.getProperty(key)
        if cached in (MOTOR_ADMOB, MOTOR_VAST):
            return (cached, 'dispositivo-fixo-sem-fallback')
        try:
            if _variante is not None and hasattr(_variante, 'classificar_dispositivo'):
                tipo = _variante.classificar_dispositivo()[0]
            else:
                tipo = _dispositivo_atual()
        except Exception:
            tipo = 'unknown'
        motor = MOTOR_ADMOB if tipo == 'mobile' else MOTOR_VAST
        window.setProperty(key, motor)
        return (motor, 'dispositivo-fixo-sem-fallback')'''

def python_source(name,source):
 if name=='smart_ads.py':
  result=replace_function(source,'motor_anuncio',ORIGINAL_POLICY)
  def outside(text):
   n=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name=='motor_anuncio')
   lines=text.splitlines(True);return ''.join(lines[:n.lineno-1])+''.join(lines[n.end_lineno:])
  assert outside(source)==outside(result),'Only original motor_anuncio may change'
 elif name=='ads_admob.py':result=once(source,'ENABLED = False','ENABLED = True')
 else:raise ValueError(name)
 compile(result,name,'exec');return result

def native_source(source):
 result=source
 for signature in METHODS:
  m=smali_method(result,signature);method=m[0]
  instructions=[s.strip() for s in method.splitlines() if s.strip() and not s.strip().startswith(('.',':','#'))]
  assert instructions[:2]==['const/4 v0, 0x0','return v0'],signature
  # Remove only the temporary early-false policy, leaving the full original
  # authorization/classification/allowed implementation and all callbacks.
  after,count=re.subn(r'(?m)^    const/4 v0, 0x0\s*\n    return v0\s*\n','',method,count=1)
  assert count==1
  result=result[:m.start()]+after+result[m.end():]
 return result

def audit(base,candidate,w):
 w=Path(w);out=w/'release';assert sha(Path(base).read_bytes())==BASE_SHA
 with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
  ai,bi=inventory(a),inventory(b);assert ai.keys()==bi.keys()
  dex=(w/'native-dex-name.txt').read_text().strip();allowed={PREFIX+n for n in PYTHON}|{dex}
  changed=sorted(p for p in ai if ai[p]!=bi[p]);assert set(changed)==allowed,changed
  for name in PYTHON:
   assert b.read(PREFIX+name).decode()==python_source(name,a.read(PREFIX+name).decode())
   (out/(name+'.diff')).write_text(''.join(difflib.unified_diff(a.read(PREFIX+name).decode().splitlines(True),b.read(PREFIX+name).decode().splitlines(True),fromfile='validated/'+name,tofile='candidate/'+name)))
  manifest_auto_init_off(b.read('AndroidManifest.xml'))
  assert a.read(PREFIX+'selection_vast.py')==b.read(PREFIX+'selection_vast.py')
  report={'base_tag':BASE_TAG,'base_sha256':BASE_SHA,'apk_sha256':sha(Path(candidate).read_bytes()),'changed':changed,'added':[],'removed':[],'preserved_entries':sum(ai[p]==bi[p] for p in ai),'only_python_motor_and_admob_enabled_flag_changed':True,'selection_episode_callbacks_vast_engine_return_vip_provider_ui_unchanged':True,'manifest_resources_libraries_unchanged':True,'physical_installation_tested':False,'physical_ad_playback_tested':False}
 (out/'preservation.json').write_text(json.dumps(report,indent=2))
 print('::notice title=Mobile AdMob restore preservation::'+json.dumps(report))
 return report

if __name__=='__main__':
 mode,base,work=sys.argv[1:];w=Path(work);out=w/'release';out.mkdir(parents=True,exist_ok=True)
 assert sha(Path(base).read_bytes())==BASE_SHA
 if mode=='prepare':
  with zipfile.ZipFile(base) as z:
   for name in PYTHON:
    f=w/'payload'/PREFIX/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(python_source(name,z.read(PREFIX+name).decode()))
  f=w/'smali'/GATE;old=f.read_text();new=native_source(old);f.write_text(new)
  (out/'DeviceAdGate.smali.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='validated/'+GATE,tofile='candidate/'+GATE)))
 elif mode=='package':
  payload={str(f.relative_to(w/'payload')):f.read_bytes() for f in (w/'payload').rglob('*') if f.is_file()}
  payload[(w/'native-dex-name.txt').read_text().strip()]=(w/'patched.dex').read_bytes()
  with zipfile.ZipFile(base) as src,zipfile.ZipFile(w/'unsigned.apk','w') as dst:
   dst.comment=src.comment
   for info in src.infolist():
    if not SIGNATURE.fullmatch(info.filename):dst.writestr(info,payload.pop(info.filename,src.read(info.filename)))
  assert not payload
 elif mode=='audit':audit(base,out/'SMARTEDTV-universal.apk',w)
 else:raise ValueError(mode)
