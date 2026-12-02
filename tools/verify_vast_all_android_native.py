#!/usr/bin/env python3
"""Signed DEX roundtrip and closed native AdMob policy, no Android SDK requests."""
import ast,difflib,json,re,sys
from pathlib import Path
from patch_vast_all_android import NATIVE_METHODS,GATE,native_source,smali_method

w=Path(sys.argv[1]);out=w/'release'
scope={'re':re};tree=ast.parse(Path('tools/verify_final_device_native.py').read_text());tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='normalized'];exec(compile(tree,'<normalizer>','exec'),scope);normalized=scope['normalized']
actual=next((w/'roundtrip').glob('smali*/smartedtv/full/DeviceAdGate.smali')).parent.parent.parent
read=lambda root:{str(p.relative_to(root)):p.read_text() for p in root.rglob('*.smali')}
before,expected,after=read(w/'original-smali'),read(w/'smali'),read(actual)
assert before.keys()==expected.keys()==after.keys()
for p in before:
 intended=native_source(p,before[p]) if p in NATIVE_METHODS else before[p]
 assert normalized(expected[p])==normalized(intended),p
 if normalized(expected[p])!=normalized(after[p]):
  (out/'native-roundtrip-error.txt').write_text(p+'\n'+'\n'.join(difflib.unified_diff(normalized(expected[p]).splitlines(),normalized(after[p]).splitlines())))
  raise AssertionError('Signed native roundtrip differs: '+p)
changed={p for p in before if normalized(before[p])!=normalized(after[p])}
assert changed==set(NATIVE_METHODS),changed
# All original code is retained. Only entry guards were inserted in four methods.
for p,sigs in NATIVE_METHODS.items():
 def without_methods(s):
  for sig in sigs:
   match=smali_method(s,sig);s=s[:match.start()]+s[match.end():]
  return normalized(s)
 assert without_methods(before[p])==without_methods(after[p]),p
 for sig in sigs:
  match=smali_method(after[p],sig)[0]
  # Symbolic execution of the actual signed gate's first two instructions.
  ins=[line.strip() for line in match.splitlines() if line.strip() and not line.strip().startswith(('.',':','#'))]
  if p==GATE:
   assert ins[:2]==['const/4 v0, 0x0','return v0'],sig
  else:
   assert ins[:4]==['invoke-static {}, Lsmartedtv/full/DeviceAdGate;->allowed()Z','move-result v0','if-nez v0, :smarted_validation_original_callback','return-void'] or (
    ins[0].endswith('DeviceAdGate;->allowed()Z') and ins[1]=='move-result v0' and ins[2].startswith('if-nez v0, :') and ins[3]=='return-void'),sig
# Existing init/load gates must remain before SDK entrypoints.
smart=after['smartedtv/full/SmartAds.smali'];method=smali_method(smart,'init(Landroid/content/Context;)V')[0]
assert method.index('DeviceAdGate;->allowed()Z')<method.index('MobileAds;->initialize(')
for cls in ('AppOpenActivity','PreRollActivity'):
 method=smali_method(after['smartedtv/full/'+cls+'.smali'],'carregar()V')[0]
 assert method.index('DeviceAdGate;->allowed()Z')<method.index(';->load(')
for ident in ('ca-app-pub-2066014755407744~5076693043','ca-app-pub-2066014755407744/4214378379','ca-app-pub-2066014755407744/3572039686'):assert ident in smart
report={'signed_roundtrip_matches_intended':True,'changed_classes':sorted(changed),'unchanged_classes':len(before)-len(changed),'added_classes':[],'removed_classes':[],'original_native_admob_code_and_ids_retained':True,'allowed_returns_false_before_original_code':True,'authorize_returns_false_before_original_code':True,'init_and_load_entrypoints_guarded':True,'late_show_callbacks_guarded':True,'physical_sdk_execution_tested':False}
(out/'native-preservation.json').write_text(json.dumps(report,indent=2))
print('::notice title=All Android VAST native gates::'+json.dumps(report))
