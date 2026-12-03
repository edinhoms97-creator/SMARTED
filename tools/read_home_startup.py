#!/usr/bin/env python3
"""Inspect pinned APK profile delivery and existing inventory; never execute it."""
import base64,gzip,hashlib,json,zipfile,os,re,subprocess
from pathlib import Path
out=Path('.cache/home-startup');apk=out/'SMARTEDTV-universal.apk'
assert hashlib.sha256(apk.read_bytes()).hexdigest()=='e29316e06b95de55d0325db9c65fd91790b44a4e4ed32d24cdbf3f40c3b48da6'
result={'sources':{},'profile_layout':[],'inventory_differences':{},'native_startup_log':(out/'native-startup.log').read_text()}
with zipfile.ZipFile(apk) as z:
 manifest=z.read('assets/smarted/profile-manifest.txt').decode()
 result['profile_manifest_excerpt']=[line for i,line in enumerate(manifest.splitlines()) if i<6 or 'BrazucaPlay.Matrix/default.py' in line or 'BrazucaPlay.Matrix-2.1.4.zip' in line]
 result['native_profile_installer']={}
 dump=next(Path(os.environ['ANDROID_HOME']).glob('build-tools/35*/dexdump'))
 for n in z.namelist():
  if not re.fullmatch(r'classes\d*\.dex',n):continue
  dex=out/n;dex.write_bytes(z.read(n))
  output=subprocess.run([str(dump),'-d',str(dex)],capture_output=True,text=True,errors='replace',check=True).stdout
  dex.unlink()
  for block in re.split(r'(?=^Class #)',output,flags=re.M):
   if not re.search(r"Class descriptor.*Lsmartedtv/",block):continue
   if any(k in block for k in ('profile-manifest','smarted/profile','seedProfile','installProfile')):
    descriptor=re.search(r"Class descriptor.*",block).group(0)
    result['native_profile_installer'][n+':'+descriptor]=block
 for p in (out/'native').rglob('logcat.txt'):
  lines=p.read_text(errors='replace').splitlines();selected=[];remaining=0
  for line in lines:
   if any(k in line.lower() for k in ('profile-manifest','smartedprofile','seedprofile','perfil','smartedinstaller','seed','smarted.full.splash','smartedtv.full.splash')):remaining=6
   if remaining:selected.append(line);remaining-=1
  result['native_logcat_profile']='\n'.join(selected[:500])
 for n in z.namelist():
  if n.startswith('assets/smarted/'):
   if n.endswith('addon.xml') or ('/' not in n[len('assets/smarted/profile/'):]) or '/packages/' in n:result['profile_layout'].append({'path':n,'size':z.getinfo(n).file_size})
  if not n.endswith(('.py','.xml','.json','.txt','.properties')) or z.getinfo(n).file_size>200000:continue
  if n.startswith('assets/smarted/profile/'):continue
  raw=z.read(n).decode(errors='replace')
  if ('smarted/profile' in raw or 'smarted.seed' in raw or 'profile-seed' in raw or 'def repair_profile' in raw or ('copy' in raw and 'guisettings.xml' in raw and 'profile' in raw)):
   result['sources'][n]=raw
for label in ('tracking_f','confirmed_9436'):
 inventories={}
 for p in (out/'history').rglob('inventory.json'):
  if p.parent.name in ('current',label):inventories[p.parent.name]=json.loads(p.read_text())
 if len(inventories)==2:
  a,b=inventories[label],inventories['current'];result['inventory_differences'][label]=[n for n in sorted(a.keys()|b.keys()) if a.get(n)!=b.get(n)]
(out/'startup.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
blob=base64.b64encode(gzip.compress(json.dumps(result).encode())).decode();parts=[blob[i:i+3700] for i in range(0,len(blob),3700)];assert len(parts)<=32,len(parts)
folder=out/'notices';folder.mkdir(exist_ok=True)
for i,data in enumerate(parts):(folder/('%d-%02d.txt'%(i//8,i))).write_text('::notice title=Home startup source chunk::'+json.dumps(dict(part=i,total=len(parts),data=data))+'\n')
