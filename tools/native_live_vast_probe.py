#!/usr/bin/env python3
"""Host driver for native Kodi playback on a DISPOSABLE Android profile.

APK/production module bytes remain unchanged. Explicit lab-only differences:
stock bootstrap disabled in ephemeral profile to avoid production ad requests;
original Python modules loaded by lab script; VAST download is a local fixture;
temporary lab addon launches script through native RPC; keymap is a fallback. Not user's device/catalog/Clickadilla validation.
"""
import base64,gzip,json,re,socket,subprocess,time,threading,hashlib,zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path

def run_probe(adb,evidence,apk):
    evidence=Path(evidence);folder=Path('.cache/native-live-vast').resolve();folder.mkdir(parents=True,exist_ok=True)
    report={'kind':'native-Kodi-controlled-media-and-VAST-fixture; not user/catalog/provider validation',
            'apk_sha256':hashlib.sha256(Path(apk).read_bytes()).hexdigest(),'apk_modified':False,
            'profile_lab_changes':['stop stock bootstrap script only in ephemeral lab; block production HTTP ad traffic for test UID',
                'add temporary script.smartedtv.vastlab addon and fallback keymap; no VIP setting changes'],
            'status':'preparing','production_tracking_sent':False,'cycles':[]}
    def cmd(*args,timeout=30):
        try:
            r=subprocess.run([adb,'-s','emulator-5554',*args],capture_output=True,timeout=timeout)
            return {'code':r.returncode,'output':(r.stdout+r.stderr).decode(errors='replace')[-2500:]}
        except subprocess.TimeoutExpired:return {'code':None,'output':'timeout'}
    def rpc(method,params=None):
        try:
            with socket.create_connection(('127.0.0.1',19090),timeout=5) as s:
                s.settimeout(5);s.sendall((json.dumps(dict(jsonrpc='2.0',id=1,method=method,params=params or {}))+'\n').encode());data=b''
                while len(data)<1048576:
                    data+=s.recv(65536)
                    try:return json.loads(data)
                    except ValueError:pass
        except OSError as e:return {'transport_error':type(e).__name__}
    def save():
        (evidence/'native-live-vast.json').write_text(json.dumps(report,indent=2)+'\n')
        # Compact summary is not proof of completion; raw event log preserved too.
        print('::notice title=Native live VAST lab status::'+json.dumps({k:v for k,v in report.items() if k in ('kind','apk_sha256','apk_modified','status','error','rpc_probe','disable_stock_service','native','firewall','stop_stock_service_key')})[:3900])
    server=None;live=None
    try:
        cmd('root');cmd('wait-for-device');cmd('forward','tcp:19090','tcp:9090')
        report['rpc_probe']=rpc('JSONRPC.Ping')
        if report['rpc_probe'].get('result')!='pong':report['status']='blocked-native-rpc-unavailable';return report
        # System service addons may reject disable via RPC. StopScript is a
        # native supported builtin instead; independently block this app UID's
        # production HTTP(S) traffic BEFORE any media fixture is requested.
        report['disable_stock_service']=rpc('Addons.SetAddonEnabled',{'addonid':'service.smarted.bootstrap','enabled':False})
        packages=cmd('shell','cmd','package','list','packages','-U','smartedtv.full')
        match=re.search(r'uid:(\d+)',packages['output'])
        if not match:report['status']='blocked-cannot-find-app-uid';return report
        report['firewall']=[cmd('shell','iptables','-I','OUTPUT','1','-m','owner','--uid-owner',match.group(1),'!','-d','10.0.2.2','-p','tcp','--dport',port,'-j','REJECT') for port in ('80','443')]
        if any(row['code']!=0 for row in report['firewall']):report['status']='blocked-cannot-isolate-production-http';return report
        report['ipv6_default_route']=cmd('shell','ip','-6','route','show','default')
        if report['ipv6_default_route']['output'].strip():
            ipv6=[cmd('shell','ip6tables','-I','OUTPUT','1','-m','owner','--uid-owner',match.group(1),'-p','tcp','--dport',port,'-j','REJECT') for port in ('80','443')]
            report['firewall_ipv6']=ipv6
            if any(row['code']!=0 for row in ipv6):report['status']='blocked-cannot-isolate-ipv6-http';return report
        ffmpeg=['ffmpeg','-hide_banner','-loglevel','error','-y']
        for name,seconds,color in [('ad.mp4',24,'blue'),('content.mp4',120,'green')]:
            subprocess.run(ffmpeg+['-f','lavfi','-i',f'color=c={color}:s=320x180:r=25','-f','lavfi','-i','sine=frequency=660:sample_rate=44100',
              '-t',str(seconds),'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-g','50','-c:a','aac','-movflags','+faststart',str(folder/name)],check=True,timeout=90)
        report['media_probe']=json.loads(subprocess.check_output(['ffprobe','-v','quiet','-show_format','-show_streams','-of','json',str(folder/'ad.mp4')]))
        class Handler(SimpleHTTPRequestHandler):
            def do_GET(self):
                if self.path.startswith('/pixel/'):
                    self.send_response(204);self.end_headers();self.log_message('PIXEL %s',self.path);return
                super().do_GET()
            def log_message(self,fmt,*args):
                with (evidence/'native-lab-http.jsonl').open('a') as f:f.write(json.dumps({'at':time.time(),'message':fmt%args})+'\n')
        server=ThreadingHTTPServer(('0.0.0.0',18765),partial(Handler,directory=str(folder)))
        threading.Thread(target=server.serve_forever,daemon=True).start()
        live_log=(folder/'live-ffmpeg.log').open('w')
        live=subprocess.Popen(ffmpeg+['-re','-stream_loop','-1','-i',str(folder/'content.mp4'),'-c','copy','-f','hls','-hls_time','2','-hls_list_size','12',
             '-hls_flags','delete_segments+omit_endlist',str(folder/'live.m3u8')],stdout=live_log,stderr=live_log)
        module_dir=folder/'original';module_dir.mkdir(exist_ok=True)
        with zipfile.ZipFile(apk) as z:
            prefix='assets/addons/service.smarted.bootstrap/'
            for n in z.namelist():
                if n.startswith(prefix) and n.endswith('.py'):(module_dir/Path(n).name).write_bytes(z.read(n))
        script=Path('tools/native_live_vast_script.py')
        remote='/sdcard/SMARTEDVastLab'
        report['mkdir']=cmd('shell','mkdir','-p',remote)
        report['push_lib']=cmd('push',str(module_dir),remote+'/original')
        report['push_script']=cmd('push',str(script),remote+'/probe.py')
        # A Python modal welcome can swallow function keys. A disposable user
        # script addon lets native Addons.ExecuteAddon launch the probe directly.
        addon=folder/'script.smartedtv.vastlab';addon.mkdir(exist_ok=True)
        (addon/'addon.xml').write_text('<addon id="script.smartedtv.vastlab" name="Native VAST lab" version="1.0.0" provider-name="local-test"><requires><import addon="xbmc.python" version="3.0.0"/></requires><extension point="xbmc.python.script" library="default.py"/><extension point="xbmc.addon.metadata"><summary lang="en_GB">Disposable local test only</summary><description lang="en_GB">Native fixture runner, not production</description><platform>all</platform><license>MIT</license></extension></addon>')
        (addon/'default.py').write_bytes(script.read_bytes())
        addon_parent='/sdcard/Android/data/smartedtv.full/files/.kodi/addons'
        cmd('shell','mkdir','-p',addon_parent)
        report['test_addon_push']=cmd('push',str(addon),addon_parent+'/script.smartedtv.vastlab')

        keymap=folder/'native-vast-lab.xml';keymap.write_text('<keymap><global><keyboard><f11>StopScript(service.smarted.bootstrap)</f11><f12>RunScript(/sdcard/SMARTEDVastLab/probe.py)</f12></keyboard></global></keymap>')
        profile='/sdcard/Android/data/smartedtv.full/files/.kodi/userdata/keymaps'
        cmd('shell','mkdir','-p',profile);report['keymap_push']=cmd('push',str(keymap),profile+'/native-vast-lab.xml')
        report['restart_stop']=cmd('shell','am','force-stop','smartedtv.full');report['restart_launch']=cmd('shell','am','start','-W','-n','smartedtv.full/smartedtv.full.Splash',timeout=60)
        # Native cold ARM interpreter restart is slow. F12 keymap is loaded at boot.
        time.sleep(45)
        report['lab_addon_details']=rpc('Addons.GetAddonDetails',{'addonid':'script.smartedtv.vastlab','properties':['enabled','path']})
        report['lab_addon_enable']=rpc('Addons.SetAddonEnabled',{'addonid':'script.smartedtv.vastlab','enabled':True})
        report['lab_addon_execute']=rpc('Addons.ExecuteAddon',{'addonid':'script.smartedtv.vastlab','wait':False})
        if report['lab_addon_execute'].get('result')!='OK':
            report['stop_stock_service_key']=cmd('shell','input','keyevent','141');time.sleep(5);report['launch_lab_key']=cmd('shell','input','keyevent','142')
        launch_deadline=time.monotonic()+70;deadline=time.monotonic()+420;events=[]
        while time.monotonic()<deadline:
            out=cmd('exec-out','cat',remote+'/result.json')
            if out['code']==0:
                try:
                    # Read full result, not command tail.
                    raw=subprocess.check_output([adb,'-s','emulator-5554','exec-out','cat',remote+'/result.json'],timeout=15)
                    native=json.loads(raw);report['native']=native;report['status']=native.get('status','native-result');break
                except (ValueError,subprocess.SubprocessError):pass
            started=cmd('shell','test','-f',remote+'/events.jsonl')
            if started['code']!=0 and time.monotonic()>launch_deadline:
                report['status']='blocked-native-script-not-launched';break
            time.sleep(8)
        else:report['status']='native-script-not-completed-before-deadline'
        for filename in ('events.jsonl','result.json'):
            exists=cmd('shell','test','-f',remote+'/'+filename)['code']==0
            data=subprocess.run([adb,'-s','emulator-5554','exec-out','cat',remote+'/'+filename],capture_output=True,timeout=20) if exists else None
            (evidence/('native-lab-'+filename)).write_bytes(data.stdout if data is not None and data.returncode==0 else b'')
        if (evidence/'native-lab-events.jsonl').exists():
            raw=(evidence/'native-lab-events.jsonl').read_text(errors='replace')
            encoded=base64.b64encode(gzip.compress(raw.encode())).decode()
            (evidence/'native-lab-events-compressed.txt').write_text(encoded)
            # Emit at most 7 compact chunks, do not imply dropped logs don't exist.
            for i in range(0,min(len(encoded),7*3000),3000):print('::notice title=Native VAST event trace::'+json.dumps({'part':i//3000,'total':(len(encoded)+2999)//3000,'data':encoded[i:i+3000]}))
    except Exception as e:
        report['status']='lab-driver-error';report['error']=type(e).__name__+': '+str(e)
    finally:
        if live:live.terminate();live.wait(timeout=10)
        if server:server.shutdown();server.server_close()
        save()
    return report
