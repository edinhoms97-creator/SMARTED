#!/usr/bin/env python3
"""Only recover episode VAST callbacks that bypass the existing movie gate.
No provider/seeds/updates, native classes, engines, UI, mobile or URLs changed.
"""
import ast,difflib,hashlib,json,sys,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory

ROOT=Path(__file__).resolve().parent.parent
BASE_TAG='smartedtv-live-admob-dismiss-final-2'
BASE_SHA='7437ac4da57f682b888fc2fd57393bc1a4ca4ff9a88a18dbf8b0b50e744dddab'
PREFIX='assets/addons/service.smarted.bootstrap/'
ALLOWED={PREFIX+n for n in ('episode_vast.py','smart_ads.py','selection_vast.py')}
ADDED=PREFIX+'episode_vast.py'

def sha(data):return hashlib.sha256(data).hexdigest()
def once(source,old,new):
 assert source.count(old)==1,old[:120]
 return source.replace(old,new,1)


def transform(name,source):
 if name=='smart_ads.py':
  old='''        if usar_vast():
            import selection_vast
            if selection_vast.content_active():'''
  new='''        if usar_vast():
            import selection_vast
            import episode_vast
            if episode_vast.on_av_started(self):
                return  # explicit episode only; movie/live and mobile unchanged
            if selection_vast.content_active():'''
  after=once(source,old,new);allowed={'_talvez_mostrar'}
 elif name=='selection_vast.py':
  old="    with _identity():\n        if result and current(token):\n            _window().setProperty(PHASE, token + ':content')"
  new="""    # The device route can acquire _identity itself. Annotate the local
    # ListItem outside that lock; the original atomic check/native call stays.
    try:
        if result and current(token):
            import episode_vast
            episode_vast.mark_resolved(token, args)
    except Exception:
        pass  # annotation failure must never change original handoff
    with _identity():
        if result and current(token):
            _window().setProperty(PHASE, token + ':content')"""
  after=once(source,old,new);allowed={'handoff'}
 else:raise ValueError(name)
 compile(after,name,'exec')
 def frozen(text):
  tree=ast.parse(text)
  for node in ast.walk(tree):
   if isinstance(node,ast.FunctionDef) and node.name in allowed:node.body=[]
  return ast.dump(tree,include_attributes=False)
 assert frozen(source)==frozen(after)
 return after


def replacements(z):
 return {PREFIX+n:transform(n,z.read(PREFIX+n).decode()).encode() for n in ('smart_ads.py','selection_vast.py')}|{ADDED:(ROOT/'android-build/episode-vast/episode_vast.py').read_bytes()}


def audit(base,candidate,out):
 assert sha(Path(base).read_bytes())==BASE_SHA
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
  expected=replacements(a);ai,bi=inventory(a),inventory(b)
  changed=sorted(p for p in ai.keys()|bi.keys() if ai.get(p)!=bi.get(p))
  assert set(changed)==ALLOWED,changed
  assert all(b.read(p)==data for p,data in expected.items())
  assert not ai.keys()-bi.keys() and bi.keys()-ai.keys()=={ADDED}
  report={'base_sha256':BASE_SHA,'apk_sha256':sha(Path(candidate).read_bytes()),'changed':changed,'added':[ADDED],'removed':[], 'preserved_entries':sum(ai.get(p)==bi.get(p) for p in ai),'all_dex_manifest_resources_libs_profile_seeds_identical':all(ai.get(p)==bi.get(p) for p in ai if p.endswith('.dex') or p in ('AndroidManifest.xml','resources.arsc') or p.startswith(('lib/','assets/smarted/'))),'engine_tracking_vip_live_return_admob_config_provider_migration_identical':all(ai[PREFIX+p]==bi[PREFIX+p] for p in ('ad_return.py','ads_admob.py','ads_vast.py','ads_regra.py','vast_live.py','live_return.py','vip.py','variante.py','selection-providers.json','selection-providers.zip')),'physical_device_tests':False}
  assert report['all_dex_manifest_resources_libs_profile_seeds_identical'] and report['engine_tracking_vip_live_return_admob_config_provider_migration_identical']
  for n in ('smart_ads.py','selection_vast.py'):
   (out/(n+'.diff')).write_text(''.join(difflib.unified_diff(a.read(PREFIX+n).decode().splitlines(True),b.read(PREFIX+n).decode().splitlines(True),fromfile='base/'+n,tofile='candidate/'+n)))
  (out/'episode_vast.py.diff').write_text(''.join(difflib.unified_diff([],b.read(ADDED).decode().splitlines(True),fromfile='/dev/null',tofile='candidate/episode_vast.py')))
 (out/'preservation.json').write_text(json.dumps(report,indent=2))
 print('::notice title=Episode VAST preservation::'+json.dumps(report))
 return report


if __name__=='__main__':
 mode,base,candidate,out=sys.argv[1:];out=Path(out);out.mkdir(parents=True,exist_ok=True)
 if mode=='build':
  assert sha(Path(base).read_bytes())==BASE_SHA
  with zipfile.ZipFile(base) as src,zipfile.ZipFile(candidate,'w') as dst:
   payload=replacements(src);dst.comment=src.comment
   for info in src.infolist():
    if not SIGNATURE.fullmatch(info.filename):dst.writestr(info,payload.pop(info.filename,src.read(info.filename)))
   for name,data in payload.items():dst.writestr(name,data,compress_type=zipfile.ZIP_DEFLATED)
 elif mode=='audit':audit(base,candidate,out)
 else:raise ValueError(mode)
