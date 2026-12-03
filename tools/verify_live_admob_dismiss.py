#!/usr/bin/env python3
"""Strict signed DEX roundtrip: only existing transport + AdTela.onDestroy."""
import ast,difflib,json,re
from pathlib import Path

w=Path('.cache/live-admob-dismiss')
scope={'re':re};tree=ast.parse(Path('tools/verify_final_device_native.py').read_text());tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='normalized'];exec(compile(tree,'<native-normalizer>','exec'),scope);normalized=scope['normalized']
actual=next((w/'roundtrip').glob('smali*/smartedtv/full/SmartAds.smali')).parent.parent.parent

def read(root):return {str(p.relative_to(root)):p.read_text() for p in root.rglob('*.smali')}
before,expected,after=read(w/'original-smali'),read(w/'smali'),read(actual)
assert expected.keys()==after.keys()
for path in expected:
 if normalized(expected[path])!=normalized(after[path]):
  diff='\n'.join(difflib.unified_diff(normalized(expected[path]).splitlines(),normalized(after[path]).splitlines()))
  print('::notice title=Native dismissal mismatch::'+path+' '+diff[:2500].replace('\n','%0A'));raise AssertionError(path)
changed={p for p in before if normalized(before[p])!=normalized(after[p])}
assert changed=={'smartedtv/full/AdTela.smali','smartedtv/full/AdMobLiveResult.smali'},changed
added=set(after)-set(before)
assert added=={'smartedtv/full/AdMobLiveResult$Watch.smali'},added
path='smartedtv/full/AdTela.smali'
def freeze(source):return normalized(re.sub(r'(?ms)^\.method [^\n]* onDestroy\(\)V\n.*?^\.end method\s*','',source))
assert freeze(before[path])==freeze(after[path]),'Only AdTela.onDestroy is authorized'
assert 'Lsmartedtv/full/Licenca;->pastaAddon(Landroid/content/Context;)Ljava/io/File;' in after['smartedtv/full/AdMobLiveResult.smali']
for name in ('AdMobLiveResult.smali','AdMobLiveResult$Watch.smali'):
 a=before.get('smartedtv/full/'+name,'');b=after['smartedtv/full/'+name]
 (w/'release'/(name.replace('$','.')+'.diff')).write_text(''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='base/'+name,tofile='final/'+name)))
report={'signed_dex_matches_intended':True,'changed_classes':sorted(changed),'added_classes':sorted(added),'all_unrelated_native_classes_and_methods_preserved':True,'unchanged_classes':len(before)-len(changed),'physical_device_tested':False}
(w/'release/native-preservation.json').write_text(json.dumps(report,indent=2))
print('::notice title=Live dismissal native preservation::'+json.dumps(report))
