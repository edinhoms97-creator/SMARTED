#!/usr/bin/env python3
"""Read-only, redacted watchdog contracts from exact user-confirmed VOD APK."""
import ast,base64,gzip,hashlib,json,sys,zipfile
from inspect_ad_contract import Redact
BASE_SHA='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
PREFIX='assets/addons/service.smarted.bootstrap/'
rows=[]
with open(sys.argv[1],'rb') as f:
    assert hashlib.file_digest(f,'sha256').hexdigest()==BASE_SHA,'Not the confirmed VOD APK'
with zipfile.ZipFile(sys.argv[1]) as archive:
    for name in ('ao_vivo.py','ad_return.py'):
        raw=archive.read(PREFIX+name);tree=ast.parse(raw.decode('utf-8-sig'))
        rows.append(dict(path=PREFIX+name,sha256=hashlib.sha256(raw).hexdigest(),source=ast.unparse(Redact().visit(tree))))
    for name,functions in (('smart_ads.py',{'MonitorPreRoll'}),('ads_vast.py',{'exibir_e_devolver'})):
        raw=archive.read(PREFIX+name);tree=ast.parse(raw.decode())
        rows.append(dict(path=PREFIX+name,sha256=hashlib.sha256(raw).hexdigest(),functions={n.name:ast.unparse(Redact().visit(n)) for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in functions}))
data=base64.b64encode(gzip.compress(json.dumps(rows).encode())).decode()
for i in range(0,len(data),3200):
    print('::notice title=Live VAST watchdog contract::'+json.dumps(dict(part=i//3200,data=data[i:i+3200])))
