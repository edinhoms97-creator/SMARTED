#!/usr/bin/env python3
"""No native test fabrication: require ALL application entry hashes to match
already-executed native binary. Only APK container/signature timestamps differ.
"""
import json,sys
from pathlib import Path
source,out=map(Path,sys.argv[1:])
def find(name):
    paths=list(source.rglob(name))
    if len(paths)!=1:raise ValueError('Ambiguous or absent native evidence '+name)
    return paths[0]
old=json.loads(find('all-entries.json').read_text());new=json.loads((out/'all-entries.json').read_text())
before={r['path']:r['after_sha256'] for r in old};after={r['path']:r['after_sha256'] for r in new}
if before!=after:raise ValueError('Application bytes differ from native-executed APK; cannot reuse evidence')
preserved=json.loads(find('preservation.json').read_text())
if preserved['apk_sha256']!='da8780d10b8ec51b97fff32c55c8ba75dc1a05988517222987a50fc530a91491':raise ValueError('Wrong executed native candidate')
status=json.loads(find('native-lab-status.json').read_text())
status['native_execution_run']=46529591617
status['native_execution_commit']='495226a363dcc13b17c60c3263c4fe0a86fdd2fb'
status['native_executed_apk_sha256']=preserved['apk_sha256']
status['current_apk_repacked_with_every_application_entry_identical']=True
status['native_reexecuted_for_this_container']=False
status['all_application_entries_identical_count']=len(after)
(out/'native-lab-status.json').write_text(json.dumps(status,indent=2)+'\n')
print('::notice title=Repack native evidence provenance::'+json.dumps({k:v for k,v in status.items() if k.startswith('native_execution') or k.startswith('all_application') or k.startswith('current_apk')}))
