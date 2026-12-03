#!/usr/bin/env python3
"""Conservative native fixture reporting; never treat loading or build as success."""
import collections,json,sys
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
root,out=map(Path,sys.argv[1:])
def load(name,default):
    p=root/name
    return json.loads(p.read_text()) if p.exists() else default
def rows(name):
    p=root/name
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []
native=load('native-live-vast.json',{});events=rows('native-lab-events.jsonl');http=rows('native-lab-http.jsonl')
counts=collections.defaultdict(collections.Counter)
for row in http:
    if row.get('message','').startswith('PIXEL '):
        url=urlsplit(row['message'][6:]);counts[parse_qs(url.query).get('cycle',[''])[0]][url.path.rsplit('/',1)[-1]]+=1
cycles=[]
for name in ('live-1','live-2','live-3','later-channel','vod-before','vod-after'):
    selected=[r for r in events if r.get('cycle')==name]
    receipt=next((c.get('receipt',{}) for c in native.get('native',{}).get('cycles',[]) if c.get('cycle')==name),{})
    fresh=[]
    for row in selected:
        message=row.get('message','')
        if row.get('event')=='original-log' and '[SmartAdsLiveReturn] ' in message:
            try:fresh.append(dict(at=row['at'],**json.loads(message.split('[SmartAdsLiveReturn] ',1)[1])))
            except ValueError:pass
    def at(event):return [r['at'] for r in fresh if r['event']==event]
    completes=[r['at'] for r in selected if r.get('event')=='tracking-dispatch' and r.get('name')=='complete']
    phases=[at(e) for e in ('ad-released','new-play-request','channel-video-confirmed')]
    entered=sum(r.get('event')=='vast-cycle-enter' for r in selected)
    passed=bool(receipt.get('live_fresh_reopen_confirmed') and counts[name]['complete']==1 and len(completes)==1 and all(len(p)==1 for p in phases)
                and completes[0]<=phases[0][0]<phases[1][0]<phases[2][0] and entered==1 and counts[name]['impression']==1 and counts[name]['start']==1)
    if name.startswith('vod-'):
        passed=bool(receipt.get('motivo')=='concluido' and receipt.get('retomada_confirmada') and counts[name]['impression']==1 and counts[name]['start']==1 and counts[name]['complete']==1 and entered==1)
    c={'cycle':name,'receipt':receipt,'http_204_receipts':dict(counts[name]),'vast_cycles_entered':entered,'fresh_events':fresh,'passed':passed}
    cycles.append(c);print('::notice title=Restored ads native cycle::'+json.dumps(c))
result={'native_status':native.get('status','not-run-or-no-report'),'cycles':cycles,
        'three_live_cycles_passed':all(c['passed'] for c in cycles[:3]),
        'later_different_channel_normal_ad_observed':cycles[3]['vast_cycles_entered']==1 and counts['later-channel']['start']==1,
        'vod_before_after_native_passed':all(c['passed'] for c in cycles if c['cycle'].startswith('vod-')),
        'all_observed_impressions_once':bool([c for c in cycles if c['vast_cycles_entered']]) and all(c['http_204_receipts'].get('impression')==1 for c in cycles if c['vast_cycles_entered']),
        'physical_device_tested':False,'provider_dashboard_verified':False,'production_pixels_sent_for_test':False}
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
print('::notice title=Restored ads native summary::'+json.dumps({k:v for k,v in result.items() if k!='cycles'}))
