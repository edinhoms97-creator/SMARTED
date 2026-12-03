#!/usr/bin/env python3
"""Read/download only the verified real Dropbox file; no account mutations.
CI network check: reject redirects outside Dropbox, APK signature/package check
is done by apksigner/aapt2 in the workflow. No temporary URL is embedded.
"""
import hashlib,json,sys,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
URL='https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&dl=1'
EXPECTED_CONTENT_HASH='03c2b45efbe3256e6c11f8cc9809babe133a90b180eb007cf5908f597643e277'
redirects=[]

def allowed(url):
 host=(urlsplit(url).hostname or '').lower()
 return urlsplit(url).scheme=='https' and (host=='dropbox.com' or host.endswith('.dropbox.com') or host=='dropboxusercontent.com' or host.endswith('.dropboxusercontent.com'))
class Redirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  assert allowed(newurl),'Dropbox redirected to unexpected host'
  redirects.append(urlsplit(newurl).hostname)
  return super().redirect_request(req,fp,code,msg,headers,newurl)
path=Path(sys.argv[1]);path.parent.mkdir(parents=True,exist_ok=True)
sha=hashlib.sha256();block=bytearray();blocks=bytearray();size=0
with urllib.request.build_opener(Redirect).open(urllib.request.Request(URL,headers={'User-Agent':'Mozilla/5.0 SMARTEDTV-release-audit'}),timeout=90) as response,path.open('wb') as out:
 assert response.status==200 and allowed(response.url)
 while True:
  data=response.read(1024*1024)
  if not data:break
  out.write(data);sha.update(data);size+=len(data);block.extend(data)
  while len(block)>=4*1024*1024:blocks.extend(hashlib.sha256(block[:4*1024*1024]).digest());del block[:4*1024*1024]
if block:blocks.extend(hashlib.sha256(block).digest())
content_hash=hashlib.sha256(blocks).hexdigest()
assert size>200*1024*1024
# Exact revision inspected through the connector; avoid accidentally validating
# another concurrently published file as if it were the one inspected.
assert content_hash==EXPECTED_CONTENT_HASH,content_hash
report={'url':URL,'bytes':size,'sha256':sha.hexdigest(),'dropbox_content_hash':content_hash,'matches_connected_account_revision':True,'redirect_hosts':redirects,'github_requested':False,'download_http_200':True,'physical_device_tested':False}
path.with_suffix('.json').write_text(json.dumps(report,indent=2))
print('::notice title=Verified real Dropbox APK download::'+json.dumps(report))
