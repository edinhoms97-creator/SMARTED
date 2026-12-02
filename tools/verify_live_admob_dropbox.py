#!/usr/bin/env python3
"""Signed native roundtrip + exact unchanged-method audit, not SDK execution."""
import ast,json,re
from pathlib import Path
from patch_live_admob_dropbox import NATIVE_METHODS
w=Path('.cache/live-admob-dropbox')
# Reuse already-tested normalization of debug info, label names and goto widths.
scope={'re':re};tree=ast.parse(Path('tools/verify_final_device_native.py').read_text());tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='normalized'];exec(compile(tree,'<native-normalizer>','exec'),scope);normalized=scope['normalized']
actual=next((w/'roundtrip').glob('smali*/smartedtv/full/SmartAds.smali')).parent.parent.parent

def read(root):return {str(p.relative_to(root)):p.read_text() for p in root.rglob('*.smali')}
before,expected,after=read(w/'original-smali'),read(w/'smali'),read(actual)
assert expected.keys()==after.keys()
for path in expected:
 if normalized(expected[path])!=normalized(after[path]):
  import difflib
  diff='\n'.join(difflib.unified_diff(normalized(expected[path]).splitlines(),normalized(after[path]).splitlines()))
  print('::notice title=Native live return mismatch::'+path+' '+diff[:2500].replace('\n','%0A'));raise AssertionError(path)
allowed={'smartedtv/full/'+name+'.smali' for name in NATIVE_METHODS}
changed={p for p in before if normalized(before[p])!=normalized(after[p])}
assert changed==allowed,changed
added=set(after)-set(before)
assert 'smartedtv/full/AdMobLiveResult.smali' in added and 'smartedtv/full/DropboxUpdate.smali' in added
assert all(re.fullmatch(r'smartedtv/full/(?:AdMobLiveResult|DropboxUpdate(?:\$\$ExternalSyntheticLambda[0-9]+)?)\.smali',path) for path in added),added
for classname,methods in NATIVE_METHODS.items():
 path='smartedtv/full/'+classname+'.smali'
 def frozen(source):
  for method in methods:source=re.sub(r'(?ms)^\.method [^\n]* '+re.escape(method)+r'\n.*?^\.end method\s*','',source)
  return normalized(source)
 assert frozen(before[path])==frozen(after[path]),'Unrelated methods: '+path
report={'signed_dex_matches_intended':True,'changed_classes':sorted(changed),'added_classes':sorted(added),'all_unrelated_native_classes_and_methods_preserved':True,'unchanged_classes':len(before)-len(changed),'admob_ids_sdk_vip_native_methods_unchanged':True,'physical_device_tested':False}
(w/'release/native-preservation.json').write_text(json.dumps(report,indent=2))
print('::notice title=Live return native preservation::'+json.dumps(report))
