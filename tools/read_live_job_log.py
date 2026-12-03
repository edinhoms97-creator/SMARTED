#!/usr/bin/env python3
"""Read-only CI helper when sandbox cannot follow Actions blob log redirects.
Only re-emits already structured diagnostic notices, never raw URLs/credentials.
"""
import json,os,subprocess
repo=os.environ['GITHUB_REPOSITORY'];run=os.environ['RUN_ID']
if not run.isdecimal():raise ValueError('numeric run required')
def api(path):return subprocess.check_output(['gh','api','--allow-escape-sequences','repos/'+repo+'/'+path])
jobs=json.loads(api('actions/runs/'+run+'/jobs'))['jobs']
job=next(j for j in jobs if j['name'] in ('vast_lifecycle_release','vast_restore_stability_release','protected_external_audit / snapshot','protected_trigger_investigation / diagnose') and j.get('conclusion')!='skipped')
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
    if title in ('Selective restore signed APK','VAST lifecycle signed APK','Native live VAST lab status','Registered native lab execution','Lifecycle actual app restart'):
        rows.append((title,obj))
print('::notice title=Live job log read::'+json.dumps({'job':job['id'],'status':job['status'],'log_bytes':len(log),'structured_notices':len(rows),'read_only':True}))
for title,obj in rows[-5:]:print('::notice title=Read-only '+title+'::'+json.dumps(obj))
if job['status']=='completed' and job['name']=='protected_trigger_investigation / diagnose':
    import base64,gzip,re
    from pathlib import Path
    folder=Path('.cache/trigger-read');folder.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','run','download',run,'--name','protected-trigger-investigation','--dir',str(folder)],check=True)
    bundle={}
    native=next(folder.rglob('native-admob-bridge-redacted.txt'),None)
    if native:
        # Keep ad bridge classes in full. Kodi Main/XBMC and license classes
        # can be huge: transfer only their ad-call references, without claiming
        # this projection proves global reachability or runtime suspension.
        text=native.read_text();sections=re.split(r'(?=  Class descriptor)',text)
        kept=[];omitted=[]
        for section in sections:
            descriptor=section.splitlines()[0] if section else ''
            if re.search(r'Lsmartedtv/full/(?:SmartAds|AdTela|AppOpenActivity|PreRollActivity|Splash)',descriptor):
                kept.append(section)
            else:
                refs=[line for line in section.splitlines() if re.search(r'SmartAds|AppOpenActivity|PreRollActivity|AdTela|MobileAds|AdRequest|loadAd',line)]
                if refs:kept.append(descriptor+'\n'+'\n'.join(refs))
                omitted.append(descriptor[:200])
        native_report=next(folder.rglob('native-admob-read.json'))
        bundle['native-admob-read.json']=json.loads(native_report.read_text())
        bundle['native-admob-projection.txt']='\n'.join(kept)
        bundle['native-projection-limits.json']={'omitted_section_headers':omitted,'not_global_reachability_proof':True}
    faults=next(folder.rglob('controlled-session-failures.json'),None)
    if faults:bundle['controlled-session-failures.json']=json.loads(faults.read_text())
    # Full, unredacted native logs stay in the access-controlled artifact.
    # Read-only transfer omits media URLs/tokens, never logs account details.
    for name in ('input-inventory.json','report.json','catalog.json','result.json'):
        file=next(folder.rglob(name),None)
        if not file:continue
        obj=json.loads(file.read_text())
        if name=='catalog.json':
            obj=[{'route_sha256':__import__('hashlib').sha256(r['route'].encode()).hexdigest(),
                  'error':r['response'].get('error'), 'transport_error':r['response'].get('transport_error'),
                  'items':[{'label':f.get('label'),'filetype':f.get('filetype')} for f in r['response'].get('result',{}).get('files',[])]} for r in obj]
        if name=='result.json':obj={k:obj.get(k) for k in ('status','android_executed','install','launch','app_pid','startup_native_events')}
        # Replace complete quoted URLs, including query/header values.
        text=json.dumps(obj,ensure_ascii=False)
        bundle[name]=json.loads(re.sub(r'(?:https?|plugin)://[^\"]*','<url-redacted>',text))
    for file in folder.rglob('rpc.json'):
        text=re.sub(r'(?:https?|plugin)://[^\"]*','<url-redacted>',file.read_text())
        bundle[str(file.relative_to(folder))]=json.loads(text)
    # Verify whether the frozen candidate actually exposes the callback log
    # markers required by the diagnostic driver; absence is a TOOL limit.
    apkdir=Path('.cache/trigger-input-read');apkdir.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','release','download','smarted-external-vigia-46691361022-1','--pattern','SMARTEDTV-universal.apk','--dir',str(apkdir)],check=True)
    import hashlib,zipfile,ast
    apk=apkdir/'SMARTEDTV-universal.apk'
    assert hashlib.sha256(apk.read_bytes()).hexdigest()=='1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
    tools=Path(os.environ.get('ANDROID_HOME','/usr/local/lib/android/sdk'))/'build-tools/35.0.0'
    signature=subprocess.check_output([str(tools/'apksigner'),'verify','--verbose','--print-certs',str(apk)],text=True)
    bundle['original-apk-signature.txt']=signature
    manifest=subprocess.check_output([str(tools/'aapt2'),'dump','xmltree',str(apk),'--file','AndroidManifest.xml'],text=True)
    relevant=[];remaining=0
    for line in manifest.splitlines():
        if re.search(r'MobileAds|gms.ads|AppOpenActivity|PreRollActivity|AdActivity|AdServices|admob',line,re.I):remaining=8
        if remaining:relevant.append(line);remaining-=1
    bundle['native-admob-manifest-excerpt.txt']='\n'.join(relevant)
    observed=[]
    for path in folder.rglob('logcat.txt'):
        if 'final' not in str(path) and path.parent.name!='android-validation':continue
        for line in path.read_text(errors='replace').splitlines():
            if re.search(r'\bAds\b|MobileAds|DynamiteModule|AppOpenActivity|PreRollActivity|AdMob',line,re.I):
                observed.append(re.sub(r'(?:https?|plugin)://\S+','<url-redacted>',line))
    bundle['native-admob-log-observations.json']={'lines':observed[-100:], 'limits':'Read-only matching log lines; absence is not packet capture or global SDK call proof.'}
    with zipfile.ZipFile(apk) as archive:
        source=archive.read('assets/addons/script.smartedtv.welcome/default.py').decode()
        tree=ast.parse(source)
        callbacks={n.name:ast.get_source_segment(source,n) for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name in ('onClick','onAction')}
        bundle['exact-welcome-callback-contract.json']={'source_sha256':hashlib.sha256(source.encode()).hexdigest(),'has_control_id_marker_literal':'control_id=' in source,'has_free_button_marker_literal':'Botao 312' in source,'callbacks':callbacks}
    payload=base64.b64encode(gzip.compress(json.dumps(bundle).encode())).decode()
    transfer=Path('.cache/trigger-read-transfer');transfer.mkdir(parents=True,exist_ok=True)
    for i in range(0,len(payload),3500):
        notice=json.dumps({'part':i//3500,'total':(len(payload)+3499)//3500,'data':payload[i:i+3500]})
        (transfer/('%03d.json'%(i//3500))).write_text(notice)
        if i//3500<8:print('::notice title=Read-only trigger evidence bundle::'+notice)
    subprocess.run(['python3','tools/read_android_monitor_logs.py',str(folder)],check=True)
    raise SystemExit(0)
if job['status']=='completed':
    import base64,gzip,re
    from pathlib import Path
    folder=Path('.cache/lifecycle-read');folder.mkdir(parents=True,exist_ok=True)
    subprocess.run(['gh','run','download',run,'--name','protected-cd79319-reference-and-external-audit' if job['name']=='protected_external_audit / snapshot' else 'restored-vast-stability-candidate' if job['name']=='vast_restore_stability_release' else 'vast-lifecycle-candidate','--dir',str(folder)],check=True)
    bundle={}
    for name in ('native-results.json','preservation.json','signature.txt','base-signature.txt','history-comparison.json','INSTALLATION.md','controlled-tests.txt','native-lab-events.jsonl','native-lab-http.jsonl','smart_ads.py.diff','ads_vast.py.diff','vast_live.py.diff','ao_vivo.py.diff','tests-before-apk.txt','native-boot-summary.json','verify.txt'):
        file=next(folder.rglob(name),None)
        if file:bundle[name]=json.loads(file.read_text()) if name.endswith('.json') else file.read_text()[-14000:] if name=='verify.txt' else file.read_text()
    if job['name']=='protected_external_audit / snapshot':
        contract=next(folder.rglob('frozen-contract.json'),None)
        if contract:bundle['frozen-contract.json']=json.loads(contract.read_text())
        runtime=next(folder.rglob('result.json'),None)
        if runtime:
            r=json.loads(runtime.read_text())
            bundle['android-read-only-runtime.json']={k:r.get(k) for k in ('status','android_executed','apk_sha256','install','launch','apk_ad_module_sha256','runtime_ad_module_sha256','app_pid','startup_native_events')}
        kodi=next(folder.rglob('kodi.log'),None)
        if kodi:
            text=kodi.read_text(errors='replace')
            lines=[re.sub(r'(?:https?|plugin)://\S+','<url>',line) for line in text.splitlines() if any(x in line for x in ('gancho de intersticial ligado','nao foi possivel iniciar os gatilhos','PythonToCppException','preparando o Brazuca Play'))]
            bundle['service-boot-observations.json']={'original_monitor_ready_log_present':'gancho de intersticial ligado' in text,'startup_lines':lines[-15:],'limits':'Read-only boot observations, not proof of content/ad playback or later restart stability.'}
    badging=next(folder.rglob('badging.txt'),None)
    if badging:bundle['badging_package_and_abis']=[line for line in badging.read_text().splitlines() if line.startswith(('package:','native-code:'))]
    encoded=base64.b64encode(gzip.compress(json.dumps(bundle).encode())).decode()
    for i in range(0,len(encoded),3800):print('::notice title=Read-only native result bundle::'+json.dumps({'part':i//3800,'total':(len(encoded)+3799)//3800,'data':encoded[i:i+3800]}))
    kodi=next(folder.rglob('kodi.log'),None)
    if kodi:
        lines=[re.sub(r'(?:https?|plugin)://\S+',lambda m:m[0] if m[0].startswith('http://10.0.2.2:18765/') else '<url>',line) for line in kodi.read_text(errors='replace').splitlines() if any(s.lower() in line.lower() for s in ('CVideoPlayer','CDVD','CCurl','error','warning','timeout','deadlock'))]
        raw='\n'.join(lines).encode()[-40000:]
        encoded=base64.b64encode(gzip.compress(raw)).decode()
        for i in range(0,len(encoded),3000):print('::notice title=Read-only native log::'+json.dumps({'part':i//3000,'data':encoded[i:i+3000]}))

    http=next(folder.rglob('native-lab-http.jsonl'),None)
    if http:
        entries=[json.loads(line) for line in http.read_text().splitlines()]
        focus=[r for r in entries if not r.get('message','').startswith('PIXEL ')]
        encoded=base64.b64encode(gzip.compress(json.dumps(focus).encode())).decode()
        for i in range(0,len(encoded),3000):print('::notice title=Read-only fixture HTTP::'+json.dumps({'part':i//3000,'data':encoded[i:i+3000]}))
