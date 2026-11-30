#!/usr/bin/env python3
"""Read-only candidate evidence: native callbacks AND fixture HTTP receipts."""
import collections,json,sys
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from kodi_lab_acceptance import evaluate
root=Path(sys.argv[1])
def find(name):return next(root.rglob(name),None)
def read(name):
    p=find(name)
    return json.loads(p.read_text()) if p else {}
def rows(name):
    p=find(name)
    return [json.loads(s) for s in p.read_text().splitlines()] if p else []
native=read('native-live-vast.json');events=rows('native-lab-events.jsonl');http=rows('native-lab-http.jsonl')
pixels=collections.defaultdict(collections.Counter)
for row in http:
    message=row.get('message','')
    if message.startswith('PIXEL '):
        url=urlsplit(message[len('PIXEL '):]);cycle=parse_qs(url.query).get('cycle',['unknown'])[0]
        pixels[cycle][url.path.rsplit('/',1)[-1]]+=1
result={'native_status':native.get('status'),'candidate_applied':native.get('candidate_applied',False),
        'preservation':read('preservation.json'),'acceptance':evaluate(native,events),
        'cycles':[{**{k:v for k,v in c.items() if k in ('cycle','finished','native_milestones')},
                   'receipt':{k:v for k,v in c.get('receipt',{}).items() if k not in ('url_anuncio','anuncio')},
                   'http_204_pixel_receipts':dict(pixels[c.get('cycle')])} for c in native.get('native',{}).get('cycles',[])],
        'physical_device_tested':False,'provider_accounting_verified':False,'production_tracking_sent_for_test':False}
for c in result['cycles']:
    name=c['cycle'];matching=[r for r in events if r.get('cycle')==name]
    c['worker_ended_callback_count']=sum(r.get('event')=='callback-or-owner-call' and r.get('module')=='vast_live.py' and r.get('function')=='onPlayBackEnded' and r.get('thread')=='smarted-vast-preroll' for r in matching)
    c['restore_requests']=sum(r.get('event')=='restore-request' for r in matching)
    c['live_logs']=[r['message'] for r in matching if r.get('event')=='original-log' and '[SmartAdsLive]' in r.get('message','')]
Path('.cache/live-callback-read-summary.json').write_text(json.dumps(result,indent=2)+'\n')
# Keep annotations comfortably below platform bounds. Split by semantic block.
print('::notice title=Live callback preserved APK::'+json.dumps(result['preservation']))
print('::notice title=Live callback native acceptance::'+json.dumps(result['acceptance']))
for c in result['cycles']:print('::notice title=Live callback cycle HTTP proof::'+json.dumps(c))
