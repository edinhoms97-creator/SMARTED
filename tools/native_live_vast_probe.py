#!/usr/bin/env python3
"""Native lab only. Original APK and all existing addon modules stay unchanged.

Install ONE extra addon in extracted assets of the disposable emulator; chown
and restore its SELinux context before registering. Query the running Kodi's
schema/registry first. ACK is not execution proof: require its native event file.
Local VAST fixture and media only, never provider-accounting validation.
"""
import base64,gzip,hashlib,json,os,re,subprocess,threading,time,zipfile
from functools import partial
from http.server import ThreadingHTTPServer
from kodi_lab_http import FixtureHandler
from kodi_lifecycle_http import LifecycleFixtureHandler
from pathlib import Path
from xml.etree import ElementTree as ET
from kodi_lab_rpc import request as rpc

BASE_SHA='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
LAB_ID='script.smartedtv.vastlab'
# Confirmed special://xbmcbinaddons mapping in actual Kodi startup log.
ADDON_ROOT='/data/user/0/smartedtv.full/cache/apk/assets/addons'
REMOTE=ADDON_ROOT+'/'+LAB_ID


def run_probe(adb,evidence,apk):
    evidence=Path(evidence);evidence.mkdir(parents=True,exist_ok=True)
    folder=Path('.cache/native-live-vast').resolve();folder.mkdir(parents=True,exist_ok=True)
    report={'kind':'native-Kodi-local-media-fixture; not user/catalog/provider validation',
            'apk_sha256':hashlib.sha256(Path(apk).read_bytes()).hexdigest(),'apk_modified':False,
            'status':'preparing','production_tracking_sent':False,'cycles':[],
            'lab_only_changes':['one extra diagnostic addon in emulator extracted assets',
                'owner/SELinux context of NEW lab files only','stop original service during isolated playback',
                'app-UID production HTTP(S) rejection; fixture download injected only in lab interpreter']}
    server=None;live=None
    restored=os.environ.get('ANDROID_NATIVE_RESTORED_STABILITY')=='true'
    extended_lab=restored or os.environ.get('ANDROID_NATIVE_VAST_LIFECYCLE')=='true'
    def cmd(*args,timeout=30):
        try:
            r=subprocess.run([adb,'-s','emulator-5554',*args],capture_output=True,timeout=timeout)
            return {'code':r.returncode,'output':(r.stdout+r.stderr).decode(errors='replace')[-3500:]}
        except subprocess.TimeoutExpired:return {'code':None,'output':'timeout'}
    def remote_bytes(path):
        # exec-out may return 0 even if the remote cat failed. Check with shell.
        if cmd('shell','test','-f',path)['code']!=0:return None
        r=subprocess.run([adb,'-s','emulator-5554','exec-out','cat',path],capture_output=True,timeout=20)
        return r.stdout if r.returncode==0 else None
    def notice(title,value):print('::notice title='+title+'::'+json.dumps(value)[:3900],flush=True)
    def registry():
        return rpc('Addons.GetAddons',{'installed':True,'enabled':'all','properties':['name','path','version','enabled']})
    def permission_snapshot():
        paths=[REMOTE+'/addon.xml',REMOTE+'/default.py',ADDON_ROOT+'/service.smarted.bootstrap/addon.xml']
        return {'ls':cmd('shell','ls','-ldZ',REMOTE,*paths),
                'manifest_as_app_uid':cmd('shell','su',uid,'cat',REMOTE+'/addon.xml'),
                'stock_manifest_as_app_uid':cmd('shell','su',uid,'cat',paths[-1])}
    try:
        if restored:
            from patch_vast_restore_stability import compare
            report['candidate_preservation']=compare(os.environ['RESTORED_VAST_BASE_APK'],apk)
            report['apk_modified']=True
            report['candidate_applied']=True
        elif os.environ.get('ANDROID_NATIVE_VAST_LIFECYCLE')=='true':
            from patch_vast_lifecycle import compare
            report['candidate_preservation']=compare(os.environ['VAST_LIFECYCLE_BASE_APK'],apk)
            report['apk_modified']=True
            report['candidate_applied']=True
        elif os.environ.get('ANDROID_NATIVE_LIVE_ORCHESTRATION')=='true':
            from patch_live_orchestration import compare
            report['candidate_preservation']=compare(os.environ['LIVE_ORCHESTRATION_BASE_APK'],apk)
            report['apk_modified']=True
            report['candidate_applied']=True
        elif os.environ.get('ANDROID_NATIVE_LIVE_REOPEN')=='true':
            from patch_live_reopen import compare
            report['candidate_preservation']=compare(os.environ['LIVE_REOPEN_BASE_APK'],apk)
            report['apk_modified']=True
            report['candidate_applied']=True
        elif os.environ.get('ANDROID_NATIVE_LIVE_CALLBACK_CANDIDATE')=='true':
            from patch_live_callbacks import compare
            report['candidate_preservation']=compare(os.environ['LIVE_CALLBACK_BASE_APK'],apk)
            report['apk_modified']=True
            report['candidate_applied']=True
        elif report['apk_sha256']!=BASE_SHA:
            raise ValueError('Native lab only accepts approved-VOD baseline or audited live callback candidate')
        cmd('root');cmd('wait-for-device');cmd('forward','tcp:19090','tcp:9090')
        report['rpc_probe']=rpc('JSONRPC.Ping')
        if report['rpc_probe'].get('result')!='pong':report['status']='blocked-native-rpc-unavailable';return report
        report['application']=rpc('Application.GetProperties',{'properties':['name','version']})
        report['jsonrpc_version']=rpc('JSONRPC.Version')
        report['execute_schema']=rpc('JSONRPC.Introspect',{'getmetadata':True,'filterbytransport':False,'filter':{'id':'Addons.ExecuteAddon','type':'method','getreferences':True}})
        report['addons_before']=registry()
        notice('Actual Kodi API contract',{'application':report['application'],'jsonrpc':report['jsonrpc_version'],'execute':report['execute_schema'].get('result',{}).get('methods',{})})
        (evidence/'actual-kodi-api.json').write_text(json.dumps({k:report[k] for k in ('application','jsonrpc_version','execute_schema','addons_before')},indent=2)+'\n')
        packages=cmd('shell','cmd','package','list','packages','-U','smartedtv.full')
        match=re.search(r'uid:(\d+)',packages['output'])
        if not match:report['status']='blocked-cannot-find-app-uid';return report
        uid=match.group(1);report['app_uid']=uid
        report['firewall']=[cmd('shell','iptables','-I','OUTPUT','1','-m','owner','--uid-owner',uid,'!','-d','10.0.2.2','-p','tcp','--dport',p,'-j','REJECT') for p in ('80','443')]
        if any(r['code']!=0 for r in report['firewall']):report['status']='blocked-cannot-isolate-production-http';return report
        ipv6=cmd('shell','ip','-6','route','show','default');report['ipv6_default_route']=ipv6
        if ipv6['output'].strip():
            report['firewall_ipv6']=[cmd('shell','ip6tables','-I','OUTPUT','1','-m','owner','--uid-owner',uid,'-p','tcp','--dport',p,'-j','REJECT') for p in ('80','443')]
            if any(r['code']!=0 for r in report['firewall_ipv6']):report['status']='blocked-cannot-isolate-ipv6-http';return report
        addon=folder/LAB_ID;addon.mkdir(exist_ok=True)
        manifest='<?xml version="1.0" encoding="UTF-8"?><addon id="'+LAB_ID+'" name="Native VAST lab" version="1.0.1" provider-name="local-test"><requires><import addon="xbmc.python" version="3.0.0"/></requires><extension point="xbmc.python.script" library="default.py"><provides>executable</provides></extension><extension point="xbmc.addon.metadata"><summary lang="en_GB">Disposable local test only</summary><description lang="en_GB">Native fixture runner, not production</description><platform>all</platform><license>MIT</license></extension></addon>'
        ET.fromstring(manifest);(addon/'addon.xml').write_text(manifest)
        (addon/'default.py').write_bytes(Path('tools/native_vast_restore_script.py' if restored else 'tools/native_vast_lifecycle_script.py' if os.environ.get('ANDROID_NATIVE_VAST_LIFECYCLE')=='true' else 'tools/native_live_orchestration_script.py' if os.environ.get('ANDROID_NATIVE_LIVE_ORCHESTRATION')=='true' else ('tools/native_live_reopen_script.py' if os.environ.get('ANDROID_NATIVE_LIVE_REOPEN')=='true' else 'tools/native_live_vast_script.py')).read_bytes())
        originals=addon/'original';originals.mkdir(exist_ok=True);original_hashes={}
        with zipfile.ZipFile(apk) as z:
            prefix='assets/addons/service.smarted.bootstrap/'
            report['stock_manifest']=z.read(prefix+'addon.xml').decode()
            for n in z.namelist():
                if n.startswith(prefix) and n.endswith('.py'):
                    data=z.read(n);(originals/Path(n).name).write_bytes(data);original_hashes[Path(n).name]=hashlib.sha256(data).hexdigest()
        stock_xml=ET.fromstring(report['stock_manifest'])
        service_extension=next(e for e in stock_xml.findall('extension') if e.get('point')=='xbmc.service')
        (addon/'lab-config.json').write_text(json.dumps({'stock_service_id':stock_xml.attrib['id'],
            'stock_service_path':ADDON_ROOT+'/service.smarted.bootstrap/'+service_extension.attrib['library']}))
        report['original_module_hashes']=original_hashes
        # Explicitly readable files, not inherited host umask. New directory only.
        for p in addon.rglob('*'):p.chmod(0o755 if p.is_dir() else 0o644)
        addon.chmod(0o755)
        report['push']=cmd('push',str(addon),ADDON_ROOT+'/')
        report['permissions_before']=permission_snapshot()
        report['owner_fix']=cmd('shell','chown','-R',uid+':'+uid,REMOTE)
        report['context_fix']=cmd('shell','restorecon','-RF',REMOTE)
        report['permissions_after']=permission_snapshot()
        report['manifest_root_bytes_sha256']=hashlib.sha256(remote_bytes(REMOTE+'/addon.xml') or b'').hexdigest()
        if report['manifest_root_bytes_sha256']!=hashlib.sha256(manifest.encode()).hexdigest():
            report['status']='blocked-deployed-manifest-bytes-mismatch';return report
        notice('Lab deployment ownership',{'before':report['permissions_before'],'after':report['permissions_after']})
        report['restart_stop']=cmd('shell','am','force-stop','smartedtv.full')
        report['restart_launch']=cmd('shell','am','start','-W','-n','smartedtv.full/smartedtv.full.Splash',timeout=60)
        deadline=time.monotonic()+100
        while time.monotonic()<deadline:
            details=rpc('Addons.GetAddonDetails',{'addonid':LAB_ID,'properties':['path','version','enabled']},timeout=4)
            if details.get('result',{}).get('addon',{}).get('addonid')==LAB_ID:break
            time.sleep(3)
        report['addon_details']=details;report['addons_after']=registry()
        report['permissions_after_restart']=permission_snapshot()
        if 'addon' not in details.get('result',{}):
            report['status']='blocked-addon-not-registered';return report
        report['enable']=rpc('Addons.SetAddonEnabled',{'addonid':LAB_ID,'enabled':True})
        report['enabled_details']=rpc('Addons.GetAddonDetails',{'addonid':LAB_ID,'properties':['path','version','enabled']})
        if report['enabled_details'].get('result',{}).get('addon',{}).get('enabled') is not True:
            report['status']='blocked-addon-not-enabled';return report
        # Known-duration media. ffprobe duration is NOT playback proof.
        ffmpeg=['ffmpeg','-hide_banner','-loglevel','error','-y']
        for name,seconds,color in ([('ad.mp4',6 if extended_lab else 24,'blue'),('content.mp4',120,'green')]+([('long-ad.mp4',55,'blue')] if restored else [])):
            subprocess.run(ffmpeg+['-f','lavfi','-i',f'color=c={color}:s=320x180:r=25','-f','lavfi','-i','sine=frequency=660:sample_rate=44100','-t',str(seconds),'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-g','50','-c:a','aac','-movflags','+faststart',str(folder/name)],check=True,timeout=90)
        report['media_probe']=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_format','-show_streams','-of','json',str(folder/'ad.mp4')]))
        class Handler(LifecycleFixtureHandler if extended_lab else FixtureHandler):
            def do_GET(self):
                if extended_lab:
                    from urllib.parse import urlsplit,parse_qs
                    parsed=urlsplit(self.path)
                    if parsed.path=='/fixture.vast':
                        case=parse_qs(parsed.query).get('case',['unknown'])[0]
                        if not re.fullmatch(r'p[12]-[0-9]{2}-[a-z0-9]+',case):
                            self.send_error(400);return
                        if case.endswith('http503'):
                            self.send_error(503,'Controlled fixture failure');return
                        base='http://10.0.2.2:18765'
                        if case.endswith('nofill'):xml='<VAST version="3.0"/>'
                        elif case.endswith('badxml'):xml='<VAST><broken'
                        else:
                            tracks=''.join('<Tracking event="%s">%s/pixel/%s?case=%s</Tracking>'%(event,base,event,case) for event in ('start','firstQuartile','midpoint','thirdQuartile','complete','skip'))
                            media='missing-ad.mp4' if case.endswith('player404') else 'long-ad.mp4' if case.endswith('timeout') else 'ad.mp4'
                            duration='00:00:55' if case.endswith('timeout') else '00:00:06'
                            xml=('<VAST version="3.0"><Ad id="lifecycle-local"><InLine><AdSystem>LOCAL FIXTURE</AdSystem><AdTitle>6 seconds</AdTitle><Impression>'+base+'/pixel/impression?case='+case+'</Impression><Error>'+base+'/pixel/error?case='+case+'</Error><Creatives><Creative><Linear><Duration>'+duration+'</Duration><TrackingEvents>'+tracks+'</TrackingEvents><MediaFiles><MediaFile type="video/mp4" width="320" height="180">'+base+'/'+media+'?case='+case+'</MediaFile></MediaFiles></Linear></Creative></Creatives></InLine></Ad></VAST>')
                        body=xml.encode();self.send_response(200);self.send_header('Content-Type','application/xml');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
                    if parsed.path.startswith('/case/'):
                        name=parsed.path.rsplit('/',1)[-1]
                        self.path='/content.mp4' if name=='vod.mp4' else '/'+name
                if (os.environ.get('ANDROID_NATIVE_LIVE_REOPEN')=='true' or os.environ.get('ANDROID_NATIVE_LIVE_ORCHESTRATION')=='true') and self.path.startswith('/next-live.m3u8'):
                    self.path=self.path.replace('/next-live.m3u8','/live.m3u8',1)
                if self.path.startswith('/pixel/'):
                    self.send_response(204);self.end_headers();self.log_message('PIXEL %s',self.path);return
                super().do_GET()
            def log_message(self,fmt,*args):
                with (evidence/'native-lab-http.jsonl').open('a') as f:f.write(json.dumps({'at':time.time(),'message':fmt%args})+'\n')
        server=ThreadingHTTPServer(('0.0.0.0',18765),partial(Handler,directory=str(folder)));threading.Thread(target=server.serve_forever,daemon=True).start()
        live_log=(folder/'live-ffmpeg.log').open('w')
        live=subprocess.Popen(ffmpeg+['-re','-stream_loop','-1','-i',str(folder/'content.mp4'),'-c','copy','-f','hls','-hls_time','2','-hls_list_size','12','-hls_flags','delete_segments+omit_endlist',str(folder/'live.m3u8')],stdout=live_log,stderr=live_log)
        time.sleep(5)
        report['execute_request']={'addonid':LAB_ID,'params':[],'wait':False}
        report['execute']=rpc('Addons.ExecuteAddon',report['execute_request'])
        notice('Registered native lab execution',{'details':report['enabled_details'],'request':report['execute_request'],'response':report['execute']})
        if report['execute'].get('result')!='OK':report['status']='blocked-execute-rejected';return report
        # Host evidence window ONLY, never an app ad/watchdog timeout.
        lifecycle=extended_lab
        report['phases']=[]
        for desired_phase in ((1,2) if lifecycle else (1,)):
            if desired_phase==2:
                report['between_phases_force_stop']=cmd('shell','am','force-stop','smartedtv.full')
                report['between_phases_launch']=cmd('shell','am','start','-W','-n','smartedtv.full/smartedtv.full.Splash',timeout=60)
                restart_deadline=time.monotonic()+100
                while time.monotonic()<restart_deadline:
                    if rpc('JSONRPC.Ping').get('result')=='pong':break
                    time.sleep(3)
                report['phase2_execute']=rpc('Addons.ExecuteAddon',report['execute_request'])
                notice('Lifecycle actual app restart',{'stop':report['between_phases_force_stop'],'launch':report['between_phases_launch'],'execute':report['phase2_execute'],'clear_data':False})
            launch_deadline=time.monotonic()+35;deadline=time.monotonic()+(2400 if lifecycle else 600)
            while time.monotonic()<deadline:
                data=remote_bytes(REMOTE+'/result.json')
                if data:
                    try:
                        candidate=json.loads(data)
                        if not lifecycle or candidate.get('phase')==desired_phase:
                            report['native']=candidate;report['status']=candidate.get('status','native-result');report['phases'].append(candidate);break
                    except ValueError:pass
                if time.monotonic()>launch_deadline and cmd('shell','test','-f',REMOTE+'/events.jsonl')['code']!=0:
                    report['status']='blocked-native-script-not-launched';break
                time.sleep(3)
            else:report['status']='native-script-not-completed-before-deadline'
            # An aborted phase must not contaminate another case. A real app
            # force-stop/start, however, safely allows the requested restart
            # comparison even after an explicitly failed phase.
            if lifecycle and not report['phases']:
                break
    except Exception as error:
        report['status']='lab-driver-error';report['error']=type(error).__name__+': '+str(error)
    finally:
        for name in ('events.jsonl','result.json'):
            data=remote_bytes(REMOTE+'/'+name)
            (evidence/('native-lab-'+name)).write_bytes(data or b'')
        raw=(evidence/'native-lab-events.jsonl').read_bytes()
        report['tracker_event_file_bytes']=len(raw)
        try:report['tracker_start_confirmed']=any(json.loads(s).get('event')=='lab-start' for s in raw.decode().splitlines())
        except ValueError:report['tracker_start_confirmed']=False
        encoded=base64.b64encode(gzip.compress(raw)).decode();(evidence/'native-lab-events-compressed.txt').write_text(encoded)
        for i in range(0,min(len(encoded),7*3000),3000):notice('Native VAST event trace',{'part':i//3000,'total':(len(encoded)+2999)//3000,'data':encoded[i:i+3000]})
        if live:
            live.terminate()
            try:live.wait(timeout=10)
            except subprocess.TimeoutExpired:live.kill();live.wait(timeout=10)
        if server:server.shutdown();server.server_close()
        (evidence/'native-live-vast.json').write_text(json.dumps(report,indent=2)+'\n')
        notice('Native live VAST lab status',{k:report[k] for k in ('status','apk_modified','tracker_start_confirmed','tracker_event_file_bytes','native','error') if k in report})
    return report
