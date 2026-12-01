#!/usr/bin/env python3
"""Real native playback/HTTP acceptance, no simulated success."""
import json,sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
folder,out=map(Path,sys.argv[1:]);rows=[];http=[]
for name,dest in [('native-lab-events.jsonl',rows),('native-lab-http.jsonl',http)]:
    for line in (folder/name).read_text().splitlines() if (folder/name).exists() else []:
        try:dest.append(json.loads(line))
        except ValueError:pass
pixels={}
for r in http:
    message=r.get('message','')
    if message.startswith('PIXEL '):
        u=urlsplit(message[6:]);case=parse_qs(u.query).get('case',['unknown'])[0];pixels.setdefault(case,Counter())[u.path.rsplit('/',1)[-1]]+=1
cases=[]
for row in rows:
    if row.get('event')!='case-observed':continue
    c=dict(row['result']);name=c['case'];selected=[r for r in rows if r.get('case')==name and r['phase']==row['phase']];receipt=c.get('receipt',{});counts=dict(pixels.get(name,{}));good=c['mode']=='ok'
    reason=receipt.get('motivo');terminal='completed' if reason=='concluido' else 'unresolved' if not reason else 'timeout' if 'timeout' in str(reason) else 'no-fill' if reason=='vast-sem-criativo' and c['mode']=='nofill' else 'failed'
    requests=[r for r in selected if r['event']=='vast-request'];responses=[r for r in selected if r['event']=='vast-response']
    live=[dict(at=r['at'],**r['data']) for r in selected if r['event']=='live-return'];dispatched=[r for r in selected if r['event']=='tracking-dispatch']
    expected=(terminal=='completed' and counts.get('impression')==1 and counts.get('complete')==1) if good else (terminal=='timeout' and counts.get('complete',0)==0) if c['mode']=='timeout' else (terminal in ('failed','no-fill') and counts.get('impression',0)==0 and counts.get('complete',0)==0)
    content=bool(c['final_snapshot'].get('playing') and not c['final_snapshot'].get('paused') and name in str(c['final_snapshot'].get('file','')))
    pause= c['kind']!='vod' or (len(requests)==1 and all(r.get('paused') for r in requests+responses))
    c.update(phase=row['phase'],terminal=terminal,http_204=counts,request_count=len(requests),response_count=len(responses),creative_selected=any(r['event']=='creative-selected' for r in selected),live_return=live,vod_request_held=pause,correct_content=content)
    c['passed']=bool(c['entered'] and c['cycle_entries']==1 and c['released'] and not c['em_vast'] and not c['lock_held'] and content and len(requests)==1 and len(responses)==1 and pause and expected)
    if good and c['kind']=='live':
        complete=[r['at'] for r in dispatched if r['name']=='complete'];events=[[r['at'] for r in live if r.get('event')==e] for e in ('ad-released','new-play-request','channel-video-confirmed')]
        c['passed']=bool(c['passed'] and receipt.get('live_native_end_confirmed') and receipt.get('live_fresh_reopen_confirmed') and len(complete)==1 and all(len(e)==1 for e in events) and complete[0]<=events[0][0]<events[1][0]<events[2][0])
    cases.append(c)
first=[c for c in cases if c['phase']==1];result={'cases':cases,'native_attempts':len(cases),'passed_attempts':sum(c['passed'] for c in cases),'five_vod_and_five_live_before_restart_executed':sum(c['kind']=='vod' for c in first)>=5 and sum(c['kind']=='live' for c in first)>=5,
'phases_finished':[r['phase'] for r in rows if r['event']=='phase-finished'],'lab_errors':[r for r in rows if r['event']=='lab-error'],
'all_required_gates_passed':len(cases)==20 and all(c['passed'] for c in cases),'physical_device_tested':False,'provider_dashboard_verified':False,'production_pixels_sent':False,
'limits':'Native Android/Kodi and local fixture; not real catalog, real inventory, physical TV or Clickadilla accounting proof. Original request/parser/player/sender/observer functions execute, no fake callbacks. App candidate built for native testing before final publication; tests cannot precede existence of an installable lab artifact.'}
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(result,indent=2)+'\n')
# Summary first so platform per-step notice caps cannot hide it.
print('::notice title=Restored VAST native summary::'+json.dumps({k:v for k,v in result.items() if k!='cases'}))
for c in cases:print('::notice title=Restored VAST native case::'+json.dumps(c))
