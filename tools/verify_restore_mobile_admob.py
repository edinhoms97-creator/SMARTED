#!/usr/bin/env python3
"""Signed roundtrip: only remove two temporary early-false provider guards."""
import ast,difflib,json,re,sys
from pathlib import Path
from patch_restore_mobile_admob import GATE,METHODS,native_source,smali_method
w=Path(sys.argv[1]);out=w/'release'
scope={'re':re};tree=ast.parse(Path('tools/verify_final_device_native.py').read_text());tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='normalized'];exec(compile(tree,'<normalizer>','exec'),scope);normalized=scope['normalized']
actual=next((w/'roundtrip').glob('smali*/smartedtv/full/DeviceAdGate.smali')).parent.parent.parent
read=lambda root:{str(p.relative_to(root)):p.read_text() for p in root.rglob('*.smali')}
a,e,b=read(w/'original-smali'),read(w/'smali'),read(actual)
assert a.keys()==e.keys()==b.keys()
for path in a:
 expected=native_source(a[path]) if path==GATE else a[path]
 assert normalized(expected)==normalized(e[path]),path
 if normalized(b[path])!=normalized(expected):
  (out/'native-roundtrip-error.txt').write_text(path+'\n'+'\n'.join(difflib.unified_diff(normalized(expected).splitlines(),normalized(b[path]).splitlines())))
  raise AssertionError(path)
changed={path for path in a if normalized(a[path])!=normalized(b[path])};assert changed=={GATE},changed

def freeze(s):
 for signature in METHODS:
  m=smali_method(s,signature);s=s[:m.start()]+s[m.end():]
 return normalized(s)
assert freeze(a[GATE])==freeze(b[GATE])
allowed=smali_method(b[GATE],'allowed()Z')[0]
authorize=smali_method(b[GATE],'authorize(Landroid/content/Context;)Z')[0]
assert 'sget-boolean' in allowed and '->permitted:Z' in allowed
assert '->classifyMobile(' in authorize and 'sput-boolean' in authorize
for sig in METHODS:
 instructions=[s.strip() for s in smali_method(b[GATE],sig)[0].splitlines() if s.strip() and not s.strip().startswith(('.',':','#'))]
 assert instructions[:2]!=['const/4 v0, 0x0','return v0']
# Policy guards of the last validated SDK callbacks are strictly preserved.
for cls in ('AppOpenActivity$1','PreRollActivity$1'):
 assert normalized(a['smartedtv/full/'+cls+'.smali'])==normalized(b['smartedtv/full/'+cls+'.smali'])
report={'signed_roundtrip_matches_intended':True,'changed_classes':sorted(changed),'unchanged_classes':len(a)-1,'changed_methods':list(METHODS),'all_callbacks_unchanged':True,'device_classifier_unchanged':True,'only_temporary_early_false_guards_removed':True,'physical_sdk_execution_tested':False}
(out/'native-preservation.json').write_text(json.dumps(report,indent=2))
print('::notice title=Mobile AdMob restore native comparison::'+json.dumps(report))
