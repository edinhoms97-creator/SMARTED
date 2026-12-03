#!/usr/bin/env python3
"""Read existing Android artifact only; no ad execution or APK change."""
import base64,gzip,json,re,sys
from pathlib import Path
root=Path(sys.argv[1]);out={};group=sys.argv[2] if len(sys.argv)>2 else 'registration'
if group=='registration':
 for p in root.rglob('kodi.log'):
  lines=p.read_text(errors='replace').splitlines();selected=lines[:105]
  selected += [s for s in lines if any(x in s for x in ('special://','JSONRPC','vastlab','native-vast-lab','keymaps','PythonInvoker','VideoPlayer::OpenFile','OnPlayBack','Error Contents:','Traceback'))][-150:]
  out[str(p.relative_to(root))]='\n'.join(re.sub(r'https?://\S+','<redacted-url>',s) for s in selected)
elif group=='completion':
 import hashlib
 def redact_url(match):
  url=match.group(0)
  return url if url.startswith('http://10.0.2.2:18765/') else '<redacted-url>'
 for p in root.rglob('kodi.log'):
  raw=p.read_bytes();lines=raw.decode(errors='replace').splitlines()
  start=next((i for i,s in enumerate(lines) if 'VideoPlayer::OpenFile' in s),len(lines))
  selected=[{'line':i+1,'text':re.sub(r'https?://[^\s\"\'<>]+',redact_url,s)}
            for i,s in enumerate(lines) if i>=start and any(x in s for x in
            ('VideoPlayer','CDVDPlayer','CDVDInputStream','eof','EOF','CloseFile','OnPlayBack','CCurl','error','ERROR'))]
  out[str(p.relative_to(root))]={'sha256':hashlib.sha256(raw).hexdigest(),'total_lines':len(lines),'selected':selected}
elif group=='metadata':
 for p in root.rglob('*.json'):
  if p.name in ('actual-kodi-api.json','native-live-vast.json','native-lab-result.json'):
   text=p.read_text();out[p.name]=json.loads(text) if text.strip() else {'missing_native_result':True}
elif group=='events':
 for p in root.rglob('*.jsonl'):
  if p.name in ('native-lab-events.jsonl','native-lab-http.jsonl'):
   out[p.name]=p.read_text(errors='replace')
else:raise ValueError('Unknown read-only evidence group')
s=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
if len(s)>32000:raise ValueError('Evidence group exceeds annotation budget; full artifact is preserved')
for i in range(0,len(s),3200):print('::notice title=Native '+group+' artifact::'+json.dumps({'part':i//3200,'total':(len(s)+3199)//3200,'data':s[i:i+3200]}))
