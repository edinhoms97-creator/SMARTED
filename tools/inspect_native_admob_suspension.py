#!/usr/bin/env python3
"""Read-only DEX inspection, never SDK initialization or disabling by mutation.
Only app-owned ad bridge class disassembly is retained; string values redacted.
Presence/absence of calls is not declared runtime playback proof.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import zipfile

SHA='1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
CLASS=re.compile(r"Class descriptor\s*:\s*'Lsmartedtv/full/(?:SmartAds|AdTela|AppOpenActivity|PreRollActivity|Licenca|Splash|Main|XBMC)[^']*'")


def inspect(apk, dexdump, out):
    apk,out=Path(apk),Path(out);out.mkdir(parents=True,exist_ok=True)
    if hashlib.sha256(apk.read_bytes()).hexdigest()!=SHA:raise ValueError('Wrong native APK')
    rows=[];selected=[]
    with zipfile.ZipFile(apk) as z:
        for name in z.namelist():
            if not re.fullmatch(r'classes\d*\.dex',name):continue
            data=z.read(name)
            dex=out/name;dex.write_bytes(data)
            live=False;kept=[]
            with subprocess.Popen([dexdump,'-d',str(dex)],stdout=subprocess.PIPE,text=True,errors='replace') as process:
                for line in process.stdout:
                    if line.startswith('Class #'):live=False
                    if 'Class descriptor' in line:
                        live=bool(CLASS.search(line))
                    if live:
                        if 'const-string' in line:line=re.sub(r'const-string.*','const-string <literal-redacted>',line)
                        if re.search(r'^\s*value\s*:',line):line=re.sub(r'value\s*:.*','value : <literal-redacted>',line)
                        kept.append(line)
                code=process.wait()
            dex.unlink()
            if code:raise ValueError('dexdump failed')
            text=''.join(kept);selected.append('=== '+name+' ===\n'+text)
            rows.append({'dex':name,'dex_sha256':hashlib.sha256(data).hexdigest(),'selected_lines':len(kept)})
    text='\n'.join(selected);(out/'native-admob-bridge-redacted.txt').write_text(text)
    report={'apk_sha256':SHA,'apk_sha256_after_read':hashlib.sha256(apk.read_bytes()).hexdigest(),
            'dex':rows,'app_files_changed':[],'sdk_executed':False,
            'global_no_admob_runtime_proven':False,'method':'Original bridge DEX disassembly, literals redacted. Manual reachability review required.'}
    (out/'native-admob-read.json').write_text(json.dumps(report,indent=2)+'\n')
    payload=base64.b64encode(gzip.compress(json.dumps({'report':report,'disassembly':text}).encode())).decode()
    parts=[payload[i:i+3500] for i in range(0,len(payload),3500)]
    for i,data in enumerate(parts):
        (out/('native-notice-%03d.json'%i)).write_text(json.dumps({'part':i,'total':len(parts),'data':data}))
    print('::notice title=Native AdMob read-only count::'+json.dumps({'parts':len(parts),'selected_lines':sum(r['selected_lines'] for r in rows),'runtime_proven':False}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('apk');p.add_argument('dexdump');p.add_argument('out');a=p.parse_args();inspect(a.apk,a.dexdump,a.out)
