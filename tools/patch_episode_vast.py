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
ALLOWED={PREFIX+n for n in ('smart_ads.py','selection_vast.py')}
EMBED_MARKER = '\n# BEGIN EPISODE-ONLY VAST RECOVERY (no extra addon/module)\n'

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
            try:
                if on_av_started(self):
                    return  # explicit episode only; no addon import/replacement
            except Exception:
                pass  # recovery must never break the original monitor/addon
            if selection_vast.content_active():'''
  after=once(source,old,new);allowed={'_talvez_mostrar'}
 elif name=='selection_vast.py':
  old="        _window().setProperty(CURRENT, token)\n    return token"
  new="""        _window().setProperty(CURRENT, token)
        # Identity provenance only: original UUID/handoff/engine unchanged.
        # Never import an addon or inspect its ListItem in the resolver path.
        try:
            import hashlib
            origin = sys.argv[0] + query
            _window().setProperty('smarted.vast.selection.origin',
                                  token + ':' + hashlib.sha256(origin.encode('utf-8')).hexdigest())
        except Exception:
            pass  # diagnostics cannot make resolver/category navigation fail
    return token"""
  after=once(source,old,new);allowed={'begin'}
 else:raise ValueError(name)
 compile(after,name,'exec')
 def frozen(text):
  tree=ast.parse(text)
  for node in ast.walk(tree):
   if isinstance(node,ast.FunctionDef) and node.name in allowed:node.body=[]
  return ast.dump(tree,include_attributes=False)
 assert frozen(source)==frozen(after)
 if name=='smart_ads.py':
  helper=(ROOT/'android-build/episode-vast/episode_vast.py').read_text()
  # No new dependency: embedded in the already-installed monitor file. Prove
  # all new globals do not shadow ANY name referenced by the original module.
  h=ast.parse(helper)
  additions={n.name for n in h.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
  for node in h.body:
   if isinstance(node,ast.Assign):additions.update(n.id for t in node.targets for n in ast.walk(t) if isinstance(n,ast.Name))
  assert not additions & {n.id for n in ast.walk(ast.parse(source)) if isinstance(n,ast.Name)}
  after+=EMBED_MARKER+helper
 compile(after,name,'exec')
 return after


def replacements(z):
 return {PREFIX+n:transform(n,z.read(PREFIX+n).decode()).encode() for n in ('smart_ads.py','selection_vast.py')}


def audit(base,candidate,out):
 assert sha(Path(base).read_bytes())==BASE_SHA
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
  expected=replacements(a);ai,bi=inventory(a),inventory(b)
  changed=sorted(p for p in ai.keys()|bi.keys() if ai.get(p)!=bi.get(p))
  assert set(changed)==ALLOWED,changed
  assert all(b.read(p)==data for p,data in expected.items())
  assert ai.keys()==bi.keys(), 'No addon/module may be added or removed'
  report={'base_sha256':BASE_SHA,'apk_sha256':sha(Path(candidate).read_bytes()),'changed':changed,'added':[],'removed':[], 'preserved_entries':sum(ai.get(p)==bi.get(p) for p in ai),'all_dex_manifest_resources_libs_profile_seeds_identical':all(ai.get(p)==bi.get(p) for p in ai if p.endswith('.dex') or p in ('AndroidManifest.xml','resources.arsc') or p.startswith(('lib/','assets/smarted/'))),'engine_tracking_vip_live_return_admob_config_provider_migration_identical':all(ai[PREFIX+p]==bi[PREFIX+p] for p in ('ad_return.py','ads_admob.py','ads_vast.py','ads_regra.py','vast_live.py','live_return.py','vip.py','variante.py','selection-providers.json','selection-providers.zip')),'physical_device_tests':False}
  protected={p:ai[p] for p in ai if p not in ALLOWED}
  report['same_file_inventory_no_added_addon']=True
  report['all_other_addons_wizard_and_categories_identical']=all(bi[p]==ai[p] for p in ai if p not in ALLOWED and (p.startswith('assets/') or 'wizard' in p.lower()))
  report['wizard_entries_preserved']=sum('wizard' in p.lower() for p in ai)
  report['base_functional_release']=BASE_TAG
  (out/'protected-files.json').write_text(json.dumps(protected,indent=2,sort_keys=True))
  assert report['all_other_addons_wizard_and_categories_identical']
  assert report['all_dex_manifest_resources_libs_profile_seeds_identical'] and report['engine_tracking_vip_live_return_admob_config_provider_migration_identical']
  for n in ('smart_ads.py','selection_vast.py'):
   (out/(n+'.diff')).write_text(''.join(difflib.unified_diff(a.read(PREFIX+n).decode().splitlines(True),b.read(PREFIX+n).decode().splitlines(True),fromfile='base/'+n,tofile='candidate/'+n)))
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
