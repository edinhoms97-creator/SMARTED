#!/usr/bin/env python3
"""Verify decoded signed output against intended app-only smali edits, without running ads."""
import json,re
from pathlib import Path
from patch_final_device_ads import GATE,APP_ID,OPEN_ID,VIDEO_ID
w=Path('.cache/device-final');original=w/'original-smali';intended=w/'smali'
bridge=next((w/'roundtrip').glob('smali*/smartedtv/full/SmartAds.smali'))
actual=bridge.parent.parent.parent
allowed={'smartedtv/full/'+n+'.smali' for n in ('SmartAds','AdTela','AppOpenActivity','PreRollActivity','AppOpenActivity$1','PreRollActivity$1','Licenca')}
added={'smartedtv/full/DeviceAdGate.smali'}

def normalized(text):
 result=[];labels={}
 for line in text.splitlines():
  line=line.strip()
  if not line or line.startswith(('#','.line ','.local ','.end local','.restart local','.source ','.prologue','.epilogue','.param ','.end param')):continue
  if line.startswith('.method '):labels={}
  if '"' not in line:
   line=line.split('#',1)[0].strip()
   def label(m):
    if m[0] not in labels:labels[m[0]]=':label'+str(len(labels))
    return labels[m[0]]
   line=re.sub(r'(?<![A-Za-z0-9_;]):[a-zA-Z_][a-zA-Z_0-9]*',label,line)
  # DEX assembler widens only the encoding of a goto after inserted guards.
  # Preserve and compare its destination; do NOT ignore arbitrary instructions.
  line=re.sub(r'^goto/(?:16|32)(?= )','goto',line)
  result.append(line)
 return '\n'.join(result)

before={str(p.relative_to(original)):p.read_text() for p in original.rglob('*.smali')}
after={str(p.relative_to(actual)):p.read_text() for p in actual.rglob('*.smali')}
expected={str(p.relative_to(intended)):p.read_text() for p in intended.rglob('*.smali')}
assert after.keys()==expected.keys()==before.keys()|added
for p in expected:
 if normalized(expected[p])!=normalized(after[p]):
  import difflib
  diff='\n'.join(difflib.unified_diff(normalized(expected[p]).splitlines(),normalized(after[p]).splitlines(),n=3))
  (w/'native-roundtrip-error.txt').write_text(p+'\n'+diff)
  print('::notice title=Native roundtrip mismatch::'+p+' '+diff[:2500].replace('\n','%0A'))
  raise AssertionError('Signed DEX roundtrip differs from intended '+p)
changed={p for p in before if normalized(before[p])!=normalized(after[p])}
assert changed==allowed,changed
# Preserve all unrelated methods even inside the four affected bridge classes.
method_allow={'SmartAds':'init(Landroid/content/Context;)V','AdTela':'onCreate(Landroid/os/Bundle;)V','AppOpenActivity':'carregar()V','PreRollActivity':'carregar()V','Licenca':'ativa(Landroid/content/Context;)Z','AppOpenActivity$1':'onAdLoaded(Lcom/google/android/gms/ads/appopen/AppOpenAd;)V','PreRollActivity$1':'onAdLoaded(Lcom/google/android/gms/ads/interstitial/InterstitialAd;)V'}
for classname,method in method_allow.items():
 p='smartedtv/full/'+classname+'.smali'
 def frozen(s):
  return normalized(re.sub(r'(?ms)^\.method [^\n]* '+re.escape(method)+r'\n.*?^\.end method\s*','',s))
 assert frozen(before[p])==frozen(after[p]),'Unrelated native method changed '+p
smart=after['smartedtv/full/SmartAds.smali']
assert APP_ID in smart and OPEN_ID in smart and VIDEO_ID in smart
init=re.search(r'(?ms)^\.method [^\n]* init\(Landroid/content/Context;\)V\n.*?^\.end method',smart)[0]
assert init.index('SmartAds;->adsPermitidos(')<init.index('MobileAds;->initialize(')
assert init.index(GATE+'->allowed()Z')<init.index('MobileAds;->initialize(')
for name,sdk in (('AppOpenActivity','appopen/AppOpenAd;->load('),('PreRollActivity','interstitial/InterstitialAd;->load(')):
 src=after['smartedtv/full/'+name+'.smali']
 assert src.index('SmartAds;->adsPermitidos(')<src.index(sdk)
 callback=after['smartedtv/full/'+name+'$1.smali']
 assert callback.index('SmartAds;->adsPermitidos(')<callback.index(';->show(')
 assert src.index(GATE+'->allowed()Z')<src.index(sdk)
src=after['smartedtv/full/AdTela.smali']
assert src.index(GATE+'->authorize(')<src.index('SmartAds;->init(')
# No direct initialization in the new policy. Default static boolean false,
# automatic provider remains disabled (tested against binary manifest separately).
policy=after['smartedtv/full/DeviceAdGate.smali']
assert 'MobileAds;' not in policy and 'AdRequest;' not in policy
report={'signed_dex_roundtrip_matches_intended':True,'changed_existing_classes':sorted(changed),'new_classes':sorted(added),'unrelated_classes_semantically_preserved':len(before)-len(allowed),'unrelated_methods_in_bridge_preserved':True,'native_init_and_load_guards_precede_sdk_calls':True,'native_sdk_requests_executed':False,'physical_device_tested':False}
(w/'release/native-preservation.json').write_text(json.dumps(report,indent=2)+'\n')
print('::notice title=Final native bridge verification::'+json.dumps(report))
