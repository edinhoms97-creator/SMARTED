#!/usr/bin/env python3
"""Read-only decoded playback owners from the pinned approved-VOD APK."""
import ast,base64,gzip,hashlib,json,re,sys,zipfile
from inspect_ad_contract import Redact
from patch_brazuca_resolver import unpack
BASE='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
with open(sys.argv[1],'rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==BASE
rows=[]
with zipfile.ZipFile(sys.argv[1]) as z:
 for path in z.namelist():
  if not path.endswith('.py') or not any(x in path for x in ('BrazucaPlay','service.smarted','script.smarted')):continue
  try:
   source=z.read(path).decode('utf-8-sig')
   if source.startswith('#encoded by Kodi') or source.startswith("exec((_)(b'"):source,_=unpack(source)
   tree=ast.parse(source)
  except (ValueError,UnicodeError,SyntaxError):continue
  selected=[]
  for n in tree.body:
   if not isinstance(n,(ast.FunctionDef,ast.ClassDef)):continue
   text=ast.get_source_segment(source,n) or ''
   if re.search(r'onPlayBack|onAVStarted|\.stop\(|\.pause\(|PlayMedia|PlayerControl\(|RepeatOne|\.play\(|Timer\(',text):
    selected.append({'name':n.name,'source':ast.unparse(Redact().visit(n))})
  if selected:rows.append({'path':path,'sha256':hashlib.sha256(z.read(path)).hexdigest(),'functions':selected})
raw=json.dumps(rows);payload=base64.b64encode(gzip.compress(raw.encode())).decode()
shard=int(sys.argv[2]);size=16000
for i in range(shard*size,min(len(payload),(shard+1)*size),3200):print('::notice title=Native player owners::'+json.dumps({'part':i//3200,'bytes':len(payload),'data':payload[i:i+3200]}))
