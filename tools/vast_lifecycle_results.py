#!/usr/bin/env python3
"""Report actual evidence, never synthesize a successful playback."""
import json,re,sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
folder,out=map(Path,sys.argv[1:]);events=[];http=[]
for name,destination in [('native-lab-events.jsonl',events),('native-lab-http.jsonl',http)]:
    for line in (folder/name).read_text().splitlines() if (folder/name).exists() else []:
        try:destination.append(json.loads(line))
        except ValueError:pass
counts={}
for row in http:
    message=row.get('message','')
    if not message.startswith('PIXEL '):continue
    target=urlsplit(message[6:]);case=parse_qs(target.query).get('case',['unknown'])[0]
    counts.setdefault(case,Counter())[target.path.split('/')[-1]]+=1
cases=[]
for row in events:
    if row.get('event')!='case-observed':continue
    c=dict(row['result']);name=c['case'];selected=[r for r in events if r.get('case')==name]
    lc=[r['data'] for r in selected if r.get('event')=='lifecycle'];released=[r for r in lc if r.get('event')=='released']
    terminal=[r for r in lc if r.get('event')=='state' and r.get('state') in ('completed','failed','no-fill','timeout')]
    pixel=dict(counts.get(name,{}));good=c['mode']=='ok'
    expected= 'completed' if good else 'no-fill' if c['mode']=='nofill' else 'failed'
    c.update(http_204=pixel,terminal=terminal,release= released,
             request_count=sum(r.get('event')=='vast-request' for r in selected),
             callbacks=[r for r in lc if r.get('event')=='callback'],
             live_return=[r['data'] for r in selected if r.get('event')=='live-return'])
    c['passed']=bool(c['entered'] and c['released'] and not c['em_vast'] and not c['lock_held'] and c['request_count']==1
                     and len(released)==1 and len(terminal)==1 and terminal[0]['state']==expected
                     and c['final_snapshot'].get('playing') and name in str(c['final_snapshot'].get('file',''))
                     and (pixel.get('impression')==1 and pixel.get('complete')==1 if good else pixel.get('impression',0)==0 and pixel.get('complete',0)==0))
    if good and c['kind']=='live':
        c['passed']=c['passed'] and all(sum(e.get('event')==tag for e in c['live_return'])==1 for tag in ('ad-released','new-play-request','channel-video-confirmed'))
    cases.append(c)
result={'cases':cases,'native_attempts':len(cases),'passed_attempts':sum(c['passed'] for c in cases),
        'twenty_attempts_two_actual_app_sessions_passed':len(cases)==20 and all(c['passed'] for c in cases),
        'phases_finished':[r['phase'] for r in events if r.get('event')=='phase-finished'],
        'lab_errors':[r for r in events if r.get('event')=='lab-error'],
        'physical_device_tested':False,'provider_dashboard_verified':False,'production_pixels_sent':False,
        'limits':'Native Kodi emulator with local VAST/media/failures. Not physical TV, real catalog, real no-inventory or Clickadilla proof. Timeout is controlled-test-only unless observed in trace.'}
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
for c in cases:print('::notice title=Lifecycle native attempt::'+json.dumps(c))
print('::notice title=Lifecycle native summary::'+json.dumps({k:v for k,v in result.items() if k!='cases'}))
