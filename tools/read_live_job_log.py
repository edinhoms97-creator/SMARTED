#!/usr/bin/env python3
"""Read-only CI helper when sandbox cannot follow Actions blob log redirects.
Only re-emits already structured diagnostic notices, never raw URLs/credentials.
"""
import json,os,subprocess
repo=os.environ['GITHUB_REPOSITORY'];run=os.environ['RUN_ID']
if not run.isdecimal():raise ValueError('numeric run required')
def api(path):return subprocess.check_output(['gh','api','repos/'+repo+'/'+path])
jobs=json.loads(api('actions/runs/'+run+'/jobs'))['jobs']
job=next(j for j in jobs if j['name']=='vast_lifecycle_release')
log=api('actions/jobs/'+str(job['id'])+'/logs').decode(errors='replace')
rows=[]
for line in log.splitlines():
    if '::notice title=' not in line:continue
    raw=line.split('::notice title=',1)[1]
    if '::' not in raw:continue
    title,payload=raw.split('::',1)
    try:obj=json.loads(payload)
    except ValueError:continue
    # Never publish arbitrary raw job output.
    if title in ('VAST lifecycle signed APK','Native live VAST lab status','Registered native lab execution','Lifecycle actual app restart'):
        rows.append((title,obj))
print('::notice title=Live job log read::'+json.dumps({'job':job['id'],'status':job['status'],'log_bytes':len(log),'structured_notices':len(rows),'read_only':True}))
for title,obj in rows[-5:]:print('::notice title=Read-only '+title+'::'+json.dumps(obj))
