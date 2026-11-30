#!/usr/bin/env python3
"""Read existing Android artifact only; no ad execution or APK change."""
import base64,gzip,json,re,sys
from pathlib import Path
root=Path(sys.argv[1]);out={}
for p in root.rglob('kodi.log'):
 lines=p.read_text(errors='replace').splitlines()
 selected=lines[:100]
 selected += [s for s in lines if any(x in s for x in ('special://','JSONRPC','vastlab','native-vast-lab','keymaps','PythonInvoker'))][-100:]
 out[str(p.relative_to(root))]='\n'.join(re.sub(r'https?://\S+','<redacted-url>',s) for s in selected)
for p in root.rglob('native-live-vast.json'):
 r=json.loads(p.read_text());out['previous-registration']={k:v for k,v in r.items() if any(x in k for x in ('addon','push','status','rpc_probe'))}
s=base64.b64encode(gzip.compress(json.dumps(out).encode())).decode()
for i in range(0,len(s),3200):print('::notice title=Native registration artifact::'+json.dumps({'part':i//3200,'total':(len(s)+3199)//3200,'data':s[i:i+3200]}))
