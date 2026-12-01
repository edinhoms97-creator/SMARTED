#!/usr/bin/env python3
"""Read pinned original sources only; no imports, requests or playback of addon."""
import ast, base64, gzip, hashlib, json, zipfile
from pathlib import Path
from patch_brazuca_resolver import unpack, ENTRY, PACKAGE, MEMBER
BASE = '1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
p = Path('.cache/selection-flow/input/SMARTEDTV-universal.apk')
assert hashlib.sha256(p.read_bytes()).hexdigest() == BASE
result = {}
with zipfile.ZipFile(p) as z:
    for n in z.namelist():
        if n.endswith('.py') and (n.startswith('assets/addons/service.smarted.bootstrap/') or n.endswith('default.py') and ('BrazucaPlay.Matrix/' in n or 'plugin.video.smarted/' in n)):
            raw = z.read(n)
            text, _ = unpack(raw.decode())
            record = dict(sha256=hashlib.sha256(raw).hexdigest())
            if n.endswith('default.py'):
                tree = ast.parse(text)
                owners = {}
                for f in tree.body:
                    if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(isinstance(c, ast.Call) and (ast.unparse(c.func).endswith('.play') or ast.unparse(c.func).endswith('.setResolvedUrl')) for c in ast.walk(f)):
                        owners[f.name] = ast.get_source_segment(text, f)
                record.update(owners=owners, owner_callers=[dict(line=c.lineno, call=ast.unparse(c)) for c in ast.walk(tree) if isinstance(c,ast.Call) and ast.unparse(c.func) in owners], native_builtins=[dict(line=c.lineno,call=ast.unparse(c)) for c in ast.walk(tree) if isinstance(c,ast.Call) and ast.unparse(c.func).endswith('executebuiltin') and c.args and isinstance(c.args[0],ast.Constant) and isinstance(c.args[0].value,str) and any(v in c.args[0].value.lower() for v in ('playmedia','runplugin'))], router=text[-22000:], imports=[ast.unparse(x) for x in tree.body if isinstance(x,(ast.Import,ast.ImportFrom))])
            elif n.rsplit('/',1)[-1] in ('retomar.py','check.py','smart_ads.py','ads_vast.py','ads_regra.py','ao_vivo.py','ad_return.py','vast_live.py','live_return.py','vast_lifecycle.py','live_reopen.py'):
                record['source'] = text
            else:
                record['functions'] = [x.name for x in ast.parse(text).body if isinstance(x,ast.FunctionDef)]
            result[n] = record
    import io
    with zipfile.ZipFile(io.BytesIO(z.read(PACKAGE))) as inner:
        result['nested_identity'] = dict(sha256=hashlib.sha256(inner.read(MEMBER)).hexdigest())
out = Path('.cache/selection-flow/notices'); out.mkdir(parents=True, exist_ok=True)
blob = base64.b64encode(gzip.compress(json.dumps(result).encode())).decode()
parts = [blob[i:i+3700] for i in range(0, len(blob), 3700)]
assert len(parts) <= 32, len(parts)
for i, part in enumerate(parts):
    (out / ('%d-%02d.txt' % (i//8, i))).write_text('::notice title=Selection source chunk::'+json.dumps(dict(part=i,total=len(parts),data=part))+'\n')
