#!/usr/bin/env python3
"""Read-only exact final APK inspection, never contact ad/content providers."""
import ast,base64,gzip,hashlib,io,json,zipfile
from pathlib import Path
from patch_brazuca_resolver import unpack,ENTRY,PACKAGE,MEMBER
w=Path('.cache/vod-coverage');apk=w/'base/SMARTEDTV-universal.apk'
assert hashlib.sha256(apk.read_bytes()).hexdigest()=='7437ac4da57f682b888fc2fd57393bc1a4ca4ff9a88a18dbf8b0b50e744dddab'
bundle={'sources':{},'hashes':{},'owners':{},'names':[]}
with zipfile.ZipFile(apk) as z:
 bundle['names']=[n for n in z.namelist() if n.endswith('.py') and ('plugin.video.' in n or 'service.smarted.bootstrap/' in n)]
 for n in bundle['names']:
  if n==ENTRY or n.startswith('assets/addons/plugin.video.smarted/') or n.startswith('assets/addons/service.smarted.bootstrap/'):
   raw=z.read(n);bundle['hashes'][n]=hashlib.sha256(raw).hexdigest()
   if n==ENTRY:bundle['sources'][n]=unpack(raw.decode())[0]
   elif n.rsplit('/',1)[-1] in ('smart_ads.py','selection_vast.py','ads_regra.py','selection-providers.json') or n.startswith('assets/addons/plugin.video.smarted/'):bundle['sources'][n]=raw.decode()
 with zipfile.ZipFile(io.BytesIO(z.read(PACKAGE))) as a:
  raw=a.read(MEMBER);bundle['nested']={'sha256':hashlib.sha256(raw).hexdigest(),'source':unpack(raw.decode())[0]}
 for name in ('selection-providers.json','selection-providers.zip'):
  raw=z.read('assets/addons/service.smarted.bootstrap/'+name)
  if name.endswith('.json'):bundle[name]=json.loads(raw)
  else:
   with zipfile.ZipFile(io.BytesIO(raw)) as b:bundle['upgrade_hashes']={p:hashlib.sha256(b.read(p)).hexdigest() for p in b.namelist()}
(w/'inspection.json').write_text(json.dumps(bundle))
blob=base64.b64encode(gzip.compress(json.dumps(bundle).encode())).decode()
chunks=[{'part':i//3500,'data':blob[i:i+3500]} for i in range(0,len(blob),3500)]
assert len(chunks)<=96,len(chunks)
(w/'chunks.json').write_text(json.dumps(chunks))
print('::notice title=VOD coverage inspection count::'+str(len(chunks)))
