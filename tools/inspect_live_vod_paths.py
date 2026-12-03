#!/usr/bin/env python3
"""Read-only current VOD/live VAST routing and competing playback calls."""
import ast,base64,gzip,hashlib,json,re,sys,zipfile
from inspect_ad_contract import Redact
BASE='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
with open(sys.argv[1],'rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
rows=[]
with zipfile.ZipFile(sys.argv[1]) as archive:
 for name in archive.namelist():
  if not name.endswith('.py'):continue
  if not ('service.smarted.bootstrap/' in name or 'plugin.video.BrazucaPlay' in name):continue
  raw=archive.read(name)
  try:source=raw.decode('utf-8-sig');tree=ast.parse(source)
  except (SyntaxError,UnicodeError):continue
  if name.rsplit('/',1)[-1] in ('smart_ads.py','ads_vast.py','ao_vivo.py','service.py') and 'service.smarted.bootstrap/' in name:
   rows.append(dict(path=name,sha256=hashlib.sha256(raw).hexdigest(),source=ast.unparse(Redact().visit(tree))))
  else:
   selected=[]
   for node in tree.body:
    if not isinstance(node,(ast.FunctionDef,ast.ClassDef)):continue
    text=ast.get_source_segment(source,node) or ''
    if re.search(r'PlayMedia|\.stop\(|onPlayBackStopped|onPlayBackEnded|_tocar_de_novo|ao_vivo\.|Timer\(',text):
     # Whole functions of competing playback callers, capped to avoid huge addons.
     selected.append(dict(name=node.name,source=ast.unparse(Redact().visit(node))[:25000]))
   if selected:rows.append(dict(path=name,functions=selected))
payload=base64.b64encode(gzip.compress(json.dumps(rows).encode())).decode()
shard=int(sys.argv[2]) if len(sys.argv)>2 else 0
for i in range(shard*16000,min(len(payload),(shard+1)*16000),3200):print('::notice title=Live VOD paths::'+json.dumps(dict(part=i//3200,data=payload[i:i+3200])))
