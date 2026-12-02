"""Inspect only ad bridge and busy UI; never execute production ad requests."""
import base64,gzip,json,zipfile
from pathlib import Path
root=Path('.cache/device-final');bundle={}
for name in ('SmartAds','AdTela','AppOpenActivity','PreRollActivity','Licenca','AppOpenActivity$1','AppOpenActivity$1$1','PreRollActivity$1','PreRollActivity$1$1'):
 p=root/'smali/smartedtv/full'/ (name+'.smali');bundle[name+'.smali']=p.read_text()
refs=[]
for p in (root/'smali').rglob('*.smali'):
 for line in p.read_text().splitlines():
  if any(s in line for s in ('SmartAds;->init(', 'MobileAds;->initialize(', 'InterstitialAd;->load(', 'AppOpenAd;->load(', 'Licenca;->validar(')):
   refs.append([str(p.relative_to(root/'smali')),line.strip()])
bundle['native_ad_callers']=refs
for filename,line in refs:
 if 'Licenca;->validar(' in line:bundle[filename]=(root/'smali'/filename).read_text()
with zipfile.ZipFile(root/'base/SMARTEDTV-universal.apk') as z:
 for name in z.namelist():
  if 'script.smartedtv.welcome/' in name and name.endswith('.py'):
   bundle[name]=z.read(name).decode(errors='replace')
  if name.endswith('.xml') and any(s in name.lower() for s in ('busy','videofullscreen','fullscreenvideo')):
   bundle[name]=z.read(name).decode(errors='replace')
 for name in ('smart_ads.py','selection_vast.py','variante.py','ads_admob.py','vip.py'):
  bundle[name]=z.read('assets/addons/service.smarted.bootstrap/'+name).decode()
 for name in ('assets/addons/plugin.video.smarted/default.py','assets/addons/service.smarted.bootstrap/service.py'):
  bundle[name]=z.read(name).decode()
 (root/'inspection.json').write_text(json.dumps(bundle,ensure_ascii=False,indent=2))
blob=base64.b64encode(gzip.compress(json.dumps(bundle).encode())).decode()
chunks=[{'part':i//3500,'data':blob[i:i+3500]} for i in range(0,len(blob),3500)]
(root/'chunks.json').write_text(json.dumps(chunks))
for chunk in chunks[:8]:print('::notice title=Final ad bridge inspection::'+json.dumps(chunk))
