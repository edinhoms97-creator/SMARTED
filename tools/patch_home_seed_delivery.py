#!/usr/bin/env python3
"""Repair native seed integrity and keep existing VAST hooks through catalog updates.

No VAST engine, controller, player, device policy, endpoint or UI source changes.
The two original seeds must match the immutable native manifest. Existing
hash-pinned post-install migration also supports the upstream revision OBSERVED
in Android; its original SaveToFolder reapplies that migration after an update.
"""
import argparse,ast,difflib,hashlib,io,json,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
from patch_brazuca_resolver import unpack,repack
from patch_selection_flow import provider

CURRENT_SHA='e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6'
ORIGINAL_SHA='1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
UPSTREAM_SHA='fb070528314c82622739a6bde1f0db4301cc1fd3df32158c57b7901a4cddb6d9'
MANIFEST='assets/smarted/profile-manifest.txt'
MANIFEST_SHA='14470942f5fc67cb2c99315a4f3e4484d1d810737a53aba1d712320f2b355992'
PREFIX='assets/smarted/profile/'
ENTRY=PREFIX+'addons/plugin.video.BrazucaPlay.Matrix/default.py'
PACKAGE=PREFIX+'addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip'
MEMBER='plugin.video.BrazucaPlay.Matrix/default.py'
SEED_CHANGED={ENTRY,PACKAGE}
BOOT='assets/addons/service.smarted.bootstrap/'
DATA_CHANGED={BOOT+'selection-providers.json',BOOT+'selection-providers.zip'}
CHANGED=SEED_CHANGED|DATA_CHANGED


def sha(b):return hashlib.sha256(b).hexdigest()


def persist_update(source):
 """Only append exact same hash-pinned migration after original file close."""
 tree=ast.parse(source);node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='SaveToFolder')
 old=ast.get_source_segment(source,node)
 anchor='            file.write(source.decode("utf-8") if isinstance(source, bytes) else source)\n'
 assert old.count(anchor)==1
 extra='''        # Catalog updates may replace default.py; retain known VAST hooks.
        # Unknown provider revisions remain untouched by the existing hash gate.
        if filename == 'default.py' and os.path.realpath(path) == os.path.realpath(home):
            import sys as _smarted_update_sys
            import xbmcvfs as _smarted_update_vfs
            _smarted_update_boot = _smarted_update_vfs.translatePath('special://xbmc/addons/service.smarted.bootstrap')
            if _smarted_update_boot not in _smarted_update_sys.path:
                _smarted_update_sys.path.insert(0, _smarted_update_boot)
            import selection_vast as _smarted_update_vast
            _smarted_update_vast.install_provider()
'''
 new=old.replace(anchor,anchor+extra)
 assert source.count(old)==1
 result=source.replace(old,new,1);compile(result,'<catalog-update-persistence>','exec')
 a={n.name:ast.get_source_segment(source,n) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
 b={n.name:ast.get_source_segment(result,n) for n in ast.parse(result).body if isinstance(n,(ast.FunctionDef,ast.ClassDef))}
 assert a.keys()==b.keys() and all(a[k]==b[k] for k in a if k!='SaveToFolder')
 return result


def migration_payloads(current,original,upstream,out):
 assert sha(upstream)==UPSTREAM_SHA,'Upstream provider differs from actually observed Android revision'
 raw=[original.read(ENTRY),current.read(ENTRY)]
 for z in (original,current):
  with zipfile.ZipFile(io.BytesIO(z.read(PACKAGE))) as nested:raw.append(nested.read(MEMBER))
 raw.append(upstream);payloads={};out=Path(out);out.mkdir(parents=True,exist_ok=True)
 for data in raw:
  source,layers=unpack(data.decode())
  # Existing patched variants retain their exact nine handoffs/owner bodies.
  hooked=source if '_smarted_selection_vast' in source else provider(source)[0]
  final=persist_update(hooked)
  payloads[sha(data)]=repack(final,layers).encode()
  diff=''.join(difflib.unified_diff(source.splitlines(True),final.splitlines(True),fromfile=sha(data),tofile='migrated'))
  (out/('provider-'+sha(data)[:12]+'.diff')).write_text(diff)
 manifest={key:sha(data) for key,data in payloads.items()}
 bundle=io.BytesIO()
 with zipfile.ZipFile(bundle,'w') as z:
  for key,data in sorted(payloads.items()):
   info=zipfile.ZipInfo(key+'.py',(2020,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,data)
 return {BOOT+'selection-providers.json':(json.dumps(manifest,sort_keys=True)+'\n').encode(),BOOT+'selection-providers.zip':bundle.getvalue()}


def seed_audit(z):
 raw=z.read(MANIFEST)
 if sha(raw)!=MANIFEST_SHA:raise ValueError('Native-pinned seed manifest is not the original')
 rows=[];seen=set();size=0
 for line in raw.decode().splitlines():
  digest,length,relative=line.split('\t')
  if relative.startswith('/') or any(p in ('','..','.') for p in relative.split('/')) or '\\' in relative or relative in seen:raise ValueError('Unsafe or duplicate seed path')
  seen.add(relative);data=z.read(PREFIX+relative);size+=len(data)
  if sha(data)!=digest or len(data)!=int(length):rows.append(dict(path=PREFIX+relative,expected_sha256=digest,actual_sha256=sha(data),expected_size=int(length),actual_size=len(data)))
 return dict(manifest_sha256=sha(raw),files=len(seen),bytes=size,mismatches=rows)


def compare(current,candidate,out):
 out=Path(out);out.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(current) as a,zipfile.ZipFile(candidate) as b:
  old,new=inventory(a),inventory(b)
  changed=sorted(n for n in old.keys()|new.keys() if old.get(n)!=new.get(n))
  assert set(changed)==CHANGED,changed
  before,after=seed_audit(a),seed_audit(b)
  assert {r['path'] for r in before['mismatches']}==SEED_CHANGED
  assert not after['mismatches']
  assert all(old[n]==new[n] for n in old if n.endswith('.dex') or (n.startswith('assets/addons/') and n not in DATA_CHANGED))
  records={n:dict(before_sha256=old[n],after_sha256=new[n]) for n in changed}
  report=dict(base_apk_sha256=sha(Path(current).read_bytes()),apk_sha256=sha(Path(candidate).read_bytes()),changed=records,preserved_entries=sum(old[n]==new.get(n) for n in old),added=sorted(new.keys()-old.keys()),removed=sorted(old.keys()-new.keys()),before_seed=before,after_seed=after,all_dex_and_manifest_identical=True,all_system_addon_sources_including_vast_controller_identical=True,layout_and_category_mapping_identical=True,native_catalog_tested=False,upstream_supported_raw_sha256=UPSTREAM_SHA,migration_variants=json.loads(b.read(BOOT+'selection-providers.json')))
  (out/'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
  (out/'all-entries.json').write_text(json.dumps({n:dict(before_sha256=old.get(n),after_sha256=new.get(n)) for n in sorted(old.keys()|new.keys())},indent=2)+'\n')
 return report


def patch(current,original,candidate,out,upstream):
 assert sha(Path(current).read_bytes())==CURRENT_SHA
 assert sha(Path(original).read_bytes())==ORIGINAL_SHA
 with zipfile.ZipFile(current) as a,zipfile.ZipFile(original) as original:
  before=seed_audit(a);assert {r['path'] for r in before['mismatches']}==SEED_CHANGED,before
  assert not seed_audit(original)['mismatches']
  replacements={n:original.read(n) for n in SEED_CHANGED}
  replacements.update(migration_payloads(a,original,Path(upstream).read_bytes(),out))
  with zipfile.ZipFile(candidate,'w') as b:
   b.comment=a.comment
   for entry in a.infolist():
    if SIGNATURE.match(entry.filename):continue
    b.writestr(entry,replacements.get(entry.filename,a.read(entry.filename)))
 return compare(current,candidate,out)


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('current');p.add_argument('original');p.add_argument('candidate');p.add_argument('out');p.add_argument('--compare',action='store_true');p.add_argument('--upstream');a=p.parse_args()
 r=compare(a.current,a.candidate,a.out) if a.compare else patch(a.current,a.original,a.candidate,a.out,a.upstream)
 print(json.dumps(r,indent=2))
