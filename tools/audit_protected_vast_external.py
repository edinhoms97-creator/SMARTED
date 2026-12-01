#!/usr/bin/env python3
"""Read-only pinned cd79319 snapshot. No addon import, execution or VAST call.
Snapshot/archive stays in ignored CI cache/artifact, never replaces repo engine.
"""
import argparse,base64,gzip,hashlib,json,shutil,zipfile
from pathlib import Path
BASE_SHA='d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c'
COMMIT='cd79319d50581237db7629160b719a8317c3a9f8'
PREFIX='assets/addons/service.smarted.bootstrap/'
def digest(b):return hashlib.sha256(b).hexdigest()
def snapshot(apk,out):
    apk,out=Path(apk),Path(out);out.mkdir(parents=True,exist_ok=True)
    before=digest(apk.read_bytes())
    if before!=BASE_SHA:raise ValueError('Only user-selected cd79319 APK accepted')
    reference=out/'reference';reference.mkdir(exist_ok=True)
    shutil.copyfile(apk,reference/'SMARTEDTV-universal.apk')
    protected={};external={};descriptors={}
    with zipfile.ZipFile(apk) as z:
        for name in z.namelist():
            if name.startswith(PREFIX) and name.endswith('.py'):
                short=name[len(PREFIX):]
                if '/' not in short and (short.startswith(('ads_','vast_')) or short in ('smart_ads.py','live_return.py','ad_return.py')):
                    data=z.read(name);target=reference/short;target.write_bytes(data);protected[name]=digest(data)
        for name in ('service.py','ao_vivo.py','repair.py'):
            data=z.read(PREFIX+name);(reference/name).write_bytes(data)
            external[name]={'sha256':digest(data),'source':data.decode()}
        for name in z.namelist():
            if name.endswith('addon.xml') and any(x in name for x in ('smarted.bootstrap','BrazucaPlay','smartedtv.welcome')):
                descriptors[name]=z.read(name).decode()
    for name in ('ads_vast.py','smart_ads.py','vast_live.py'):
        if PREFIX+name not in protected:raise ValueError('Missing mandatory protected module '+name)
    if digest(apk.read_bytes())!=before or digest((reference/'SMARTEDTV-universal.apk').read_bytes())!=before:raise ValueError('Reference not preserved')
    report={'reference_commit':COMMIT,'apk_sha256_before':before,'apk_sha256_after':digest(apk.read_bytes()),'reference_copy_verified':True,'protected':protected,'external':external,'descriptors':descriptors,'application_files_modified':[],'vast_requests_executed':0}
    (out/'snapshot.json').write_text(json.dumps(report,indent=2)+'\n')
    encoded=base64.b64encode(gzip.compress(json.dumps(report).encode())).decode()
    # Separate workflow steps emit at most nine notices each, never truncated.
    parts=[encoded[i:i+3800] for i in range(0,len(encoded),3800)]
    for i,part in enumerate(parts):(out/('part-%03d.json'%i)).write_text(json.dumps({'part':i,'total':len(parts),'data':part}))
    (out/'manifest.json').write_text(json.dumps({'parts':len(parts),'protected':protected,'apk_sha256':before,'reference_copy_verified':True},indent=2)+'\n')
    print('::notice title=Protected VAST reference manifest::'+json.dumps({'parts':len(parts),'protected':protected,'apk_sha256':before,'reference_copy_verified':True}))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('apk');p.add_argument('out');a=p.parse_args();snapshot(a.apk,a.out)
