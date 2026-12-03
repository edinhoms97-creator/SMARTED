"""INSIDE Kodi: ten attempts per phase, repeat after actual host app restart.
No profile clearing, fake player callbacks, fake HTTP receipts or production ads.
Actual original monitor, original parser/tracking, local known 6s creative.
Driver never advances while previous worker is active: avoids older lab overlap.
"""
import hashlib,json,os,sys,threading,time,traceback
import xbmc,xbmcgui
ROOT=os.path.dirname(os.path.abspath(__file__))
EVENTS=ROOT+'/events.jsonl';RESULT=ROOT+'/result.json';PHASE=ROOT+'/phase.json'
try:phase=int(json.load(open(PHASE)))+1
except Exception:phase=1
json.dump(phase,open(PHASE,'w'))
lock=threading.RLock();origin=time.monotonic();current={'case':'setup'};cases=[]
def emit(event,**kw):
    row=dict(phase=phase,case=current['case'],event=event,at=round(time.monotonic()-origin,3),thread=threading.current_thread().name,**kw)
    with lock:
        with open(EVENTS,'a') as f:f.write(json.dumps(row,default=str)+'\n')
def label(path):
    if not path:return ''
    if '/ad.mp4' in path:return 'ad'
    if '/case/' in path:return path.split('/case/',1)[1].split('?',1)[0]
    return 'other'
def snapshot():
    p=xbmc.Player();s={'playing':p.isPlayingVideo()}
    for key,fn in [('file',lambda:label(p.getPlayingFile())),('time',p.getTime),('duration',p.getTotalTime)]:
        try:s[key]=fn()
        except Exception:s[key]=None
    return s
try:
    emit('lab-start',fixture=True,production_requests=False,real_app_restart_phase=phase)
    config=json.load(open(ROOT+'/lab-config.json'))
    xbmc.executebuiltin('StopScript(%s)'%config['stock_service_path']);xbmc.sleep(8000)
    sys.path.insert(0,ROOT+'/original')
    import smart_ads as smart
    import ads_vast as vast
    import vast_lifecycle as lifecycle
    emit('module-hashes',hashes={n:hashlib.sha256(open(ROOT+'/original/'+n,'rb').read()).hexdigest() for n in ('smart_ads.py','ads_vast.py','vast_live.py','live_return.py','vast_lifecycle.py')})
    original_fetch=vast.baixar
    def fetch(url,*args,**kw):
        if url==vast.VAST_TAG_PADRAO:
            local='http://10.0.2.2:18765/fixture.vast?case='+current['case']
            emit('vast-request',server='local-fixture',case_id=current['case'])
            response=original_fetch(local,*args,**kw)
            emit('vast-response',bytes=len(response) if response is not None else None)
            return response
        if not url.startswith('http://10.0.2.2:18765/'):
            raise RuntimeError('Non-fixture request rejected in lab')
        return original_fetch(url,*args,**kw)
    vast.baixar=fetch;smart._ads_vast=lambda:vast
    original_send=vast._vast_tracking_send
    def send(ad,event,urls,*a,**kw):
        emit('tracking-dispatch',name=event,position=kw.get('position'),creative_duration=ad.get('duracao'))
        return original_send(ad,event,urls,*a,**kw)
    vast._vast_tracking_send=send
    class NativeObserver(xbmc.Player):
        def onAVStarted(self):emit('native-av')
        def onPlayBackEnded(self):emit('native-ended')
        def onPlayBackStopped(self):emit('native-stopped')
        def onPlayBackError(self):emit('native-error')
    observer=NativeObserver()
    def log(message,*args):
        if message.startswith('[SmartAdsLifecycle] '):
            emit('lifecycle',data=json.loads(message.split('] ',1)[1]))
        elif message.startswith('[SmartAdsLiveReturn] '):
            emit('live-return',data=json.loads(message.split('] ',1)[1]))
        elif message.startswith('[SmartAdsLive] '):
            emit('live-observer',data=json.loads(message.split('] ',1)[1]))
        # Omit URL-bearing general app logs from annotations; full Kodi log is
        # still in private CI artifacts. No logging profiler slowing callbacks.
    monitor=smart.iniciar_monitor(log=log)
    if monitor is None or smart.motor_anuncio()[0]!=smart.MOTOR_VAST or smart.vip_ativo():
        raise RuntimeError('Native monitor is not eligible; no override applied')
    xbmc.executebuiltin('Dialog.Close(all,true)')
    sequence=[('vod','ok'),('vod','ok'),('live','ok'),('live','ok'),('vod','ok'),('vod','player404'),('live','nofill'),('vod','badxml'),('live','http503'),('vod','ok')]
    for number,(kind,mode) in enumerate(sequence,1):
        # The preceding worker MUST be disposed before assigning the next case.
        deadline=time.monotonic()+210
        while monitor._em_vast and time.monotonic()<deadline:xbmc.sleep(100)
        if monitor._em_vast:raise RuntimeError('Prior native attempt did not release; stop rather than contaminate next case')
        xbmc.Player().stop();xbmc.sleep(600)
        name='p%d-%02d-%s'%(phase,number,mode);current['case']=name
        route='http://10.0.2.2:18765/case/'+name+('/live.m3u8' if kind=='live' else '/vod.mp4')
        emit('content-request',number=number,kind=kind,fixture_mode=mode,route=label(route))
        item=xbmcgui.ListItem(name,path=route);item.getVideoInfoTag().setMediaType('video')
        item.setProperty('http-reconnect','true')
        playlist=xbmc.PlayList(xbmc.PLAYLIST_VIDEO);playlist.clear();playlist.add(route,item)
        # Configure fixture repeat BEFORE playback. A late RepeatOne must
        # never race the ad's own RepeatOff in the worker.
        if kind=='live':xbmc.executebuiltin('PlayerControl(RepeatOne)')
        else:xbmc.executebuiltin('PlayerControl(RepeatOff)')
        xbmc.Player().play(playlist)
        deadline=time.monotonic()+210;entered=False;released=False
        while time.monotonic()<deadline:
            # Only observe module state; do NOT set flags/reservations/results.
            if getattr(monitor,'_vast_sequence',0)>len(cases):entered=True
            if entered and not monitor._em_vast and not monitor._vast_lock.locked():
                xbmc.sleep(1500);released=True;break
            xbmc.sleep(100)
        result={'case':name,'number':number,'kind':kind,'mode':mode,'entered':entered,'released':released,
                'final_snapshot':snapshot(),'em_vast':monitor._em_vast,'lock_held':monitor._vast_lock.locked()}
        cases.append(result);emit('case-observed',result=result)
        if not released:raise RuntimeError('Native cycle not released; no next case executed')
    emit('phase-finished',cases=len(cases))
    result={'status':'native-lifecycle-phase-recorded','phase':phase,'cases':cases,'physical_tested':False,'provider_accounting_verified':False}
except Exception as error:
    emit('lab-error',error=type(error).__name__,trace=traceback.format_exc())
    result={'status':'native-lifecycle-phase-error','phase':phase,'cases':cases,'error':str(error)}
finally:
    with open(RESULT,'w') as f:json.dump(result,f,indent=2)
