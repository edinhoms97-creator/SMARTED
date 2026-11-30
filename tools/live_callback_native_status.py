#!/usr/bin/env python3
"""Record native attempt without equating CI success to playback validation."""
import json,os,sys
from pathlib import Path
from kodi_lab_acceptance import evaluate
root=Path(sys.argv[1]);out=Path(sys.argv[2])
def load(name):
    p=root/name
    return json.loads(p.read_text()) if p.exists() else {}
rows_path=root/'native-lab-events.jsonl'
rows=[json.loads(s) for s in rows_path.read_text().splitlines()] if rows_path.exists() else []
native=load('native-live-vast.json');environment=load('result.json')
r={'native_step_outcome':os.environ.get('NATIVE_STEP','unknown'),
   'environment_status':environment.get('status','no-report'),
   'native_status':native.get('status','not-run-or-no-report'),
   'physical_device_tested':False,'provider_dashboard_validated':False,
   'production_pixels_sent_for_test':False,'acceptance':evaluate(native,rows),
   'cycles':[{'cycle':c.get('cycle'),'finished':c.get('finished'),
              'receipt':{k:v for k,v in c.get('receipt',{}).items() if k not in ('anuncio','url_anuncio')}} for c in native.get('native',{}).get('cycles',[])],
   'candidate_native_ended_callbacks':[{'cycle':r.get('cycle'),'at':r.get('at'),'message':r.get('message')} for r in rows if r.get('event')=='original-log' and '[SmartAdsLive]' in r.get('message','')]}
out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2)+'\n')
