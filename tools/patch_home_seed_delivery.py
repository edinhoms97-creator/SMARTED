#!/usr/bin/env python3
"""Restore only hash-pinned profile seeds; keep current VAST runtime/migration.

SeedBase verifies its immutable manifest AND every seed file before installing
any profile. VAST already supplies a hash-pinned post-seed migration, so inline
seed edits are both unnecessary and incompatible with that native contract.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory

CURRENT_SHA='e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6'
ORIGINAL_SHA='1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
MANIFEST='assets/smarted/profile-manifest.txt'
MANIFEST_SHA='14470942f5fc67cb2c99315a4f3e4484d1d810737a53aba1d712320f2b355992'
PREFIX='assets/smarted/profile/'
CHANGED={PREFIX+'addons/plugin.video.BrazucaPlay.Matrix/default.py',PREFIX+'addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip'}


def sha(b):return hashlib.sha256(b).hexdigest()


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
  assert {r['path'] for r in before['mismatches']}==CHANGED
  assert not after['mismatches']
  assert all(old[n]==new[n] for n in old if n.endswith('.dex') or n.startswith('assets/addons/'))
  records={n:dict(before_sha256=old[n],after_sha256=new[n]) for n in changed}
  report=dict(base_apk_sha256=sha(Path(current).read_bytes()),apk_sha256=sha(Path(candidate).read_bytes()),changed=records,preserved_entries=sum(old[n]==new.get(n) for n in old),added=sorted(new.keys()-old.keys()),removed=sorted(old.keys()-new.keys()),before_seed=before,after_seed=after,all_dex_and_manifest_identical=True,all_system_addons_including_vast_migration_identical=True,layout_and_category_mapping_identical=True,native_catalog_tested=False)
  (out/'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
  (out/'all-entries.json').write_text(json.dumps({n:dict(before_sha256=old.get(n),after_sha256=new.get(n)) for n in sorted(old.keys()|new.keys())},indent=2)+'\n')
 return report


def patch(current,original,candidate,out):
 assert sha(Path(current).read_bytes())==CURRENT_SHA
 assert sha(Path(original).read_bytes())==ORIGINAL_SHA
 with zipfile.ZipFile(current) as a,zipfile.ZipFile(original) as original:
  before=seed_audit(a);assert {r['path'] for r in before['mismatches']}==CHANGED,before
  assert not seed_audit(original)['mismatches']
  with zipfile.ZipFile(candidate,'w') as b:
   b.comment=a.comment
   for entry in a.infolist():
    if SIGNATURE.match(entry.filename):continue
    b.writestr(entry,original.read(entry.filename) if entry.filename in CHANGED else a.read(entry.filename))
 return compare(current,candidate,out)


if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('current');p.add_argument('original');p.add_argument('candidate');p.add_argument('out');p.add_argument('--compare',action='store_true');a=p.parse_args()
 r=compare(a.current,a.candidate,a.out) if a.compare else patch(a.current,a.original,a.candidate,a.out)
 print(json.dumps(r,indent=2))
