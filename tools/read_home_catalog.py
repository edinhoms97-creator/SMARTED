#!/usr/bin/env python3
"""Read exact published navigation and compare history. No APK or profile writes."""
import argparse, base64, gzip, hashlib, json, subprocess, zipfile
from pathlib import Path
VERSIONS={
 'current':('smarted-selection-flow-46738089934-1','e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6'),
 'tracking_f':('smarted-original-ads-46471447379-1','a111662c26897089ddbed4c727f6e5c870f8a14df271beacc1242e922490fe57'),
 'confirmed_9436':('smarted-original-ads-45996397116-1','33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67'),
}

def main():
 out=Path('.cache/home-catalog');out.mkdir(parents=True,exist_ok=True)
 result={'snapshots':{},'sources':{}}
 for label,(tag,expected) in VERSIONS.items():
  folder=out/label;folder.mkdir(exist_ok=True);apk=folder/'SMARTEDTV-universal.apk'
  subprocess.run(['gh','release','download',tag,'--pattern',apk.name,'--dir',str(folder)],check=True)
  actual=hashlib.sha256(apk.read_bytes()).hexdigest();assert actual==expected,(label,actual)
  entries={};inventory={}
  with zipfile.ZipFile(apk) as z:
   for n in z.namelist():
    if n.endswith('/'):continue
    raw=z.read(n);h=hashlib.sha256(raw).hexdigest();inventory[n]=h
    selected=(n.startswith('assets/addons/plugin.video.smarted/') and n.endswith(('.py','.xml'))) or (n.startswith('assets/addons/skin.smartedtv.classic/') and Path(n).name in ('Home.xml','Startup.xml','Includes.xml','MyVideoNav.xml','Settings.xml')) or (n.startswith('assets/addons/service.smarted.bootstrap/') and Path(n).name in ('service.py','performance.py','skin_setup.py','favourites.py','menu_smarted.py'))
    if selected:
     entries[n]=h
     if h not in result['sources']:result['sources'][h]={'path':n,'source':raw.decode('utf-8-sig')}
  (folder/'inventory.json').write_text(json.dumps(inventory))
  result['snapshots'][label]={'tag':tag,'apk_sha256':actual,'entries':entries}
 result['current_vs_tracking_f_changed']=[n for n in result['snapshots']['current']['entries'] if result['snapshots']['current']['entries'].get(n)!=result['snapshots']['tracking_f']['entries'].get(n)]
 result['current_vs_confirmed_9436_changed']=[n for n in result['snapshots']['current']['entries'] if result['snapshots']['current']['entries'].get(n)!=result['snapshots']['confirmed_9436']['entries'].get(n)]
 (out/'sources.json').write_text(json.dumps(result,indent=2))
 blob=base64.b64encode(gzip.compress(json.dumps(result).encode())).decode();parts=[blob[i:i+3700] for i in range(0,len(blob),3700)];assert len(parts)<=48,len(parts)
 notices=out/'notices';notices.mkdir(exist_ok=True)
 for i,data in enumerate(parts):(notices/('%d-%02d.txt'%(i//8,i))).write_text('::notice title=Home catalog source chunk::'+json.dumps(dict(part=i,total=len(parts),data=data))+'\n')
if __name__=='__main__':main()
