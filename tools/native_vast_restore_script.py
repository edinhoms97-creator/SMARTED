"""Actual Kodi original monitor/playback; observational hooks in lab only.
Five VOD + five live before restart; after restart, failures/timeouts and new
requests. No synthetic callbacks or modified app flags/rules/play functions.
"""
import hashlib,json,os,sys,threading,time,traceback
import xbmc,xbmcgui
ROOT=os.path.dirname(os.path.abspath(__file__));EVENTS=ROOT+'/events.jsonl';RESULT=ROOT+'/result.json';PHASE=ROOT+'/phase.json'
try:phase=int(json.load(open(PHASE)))+1
except Exception:phase=1
json.dump(phase,open(PHASE,'w'));lock=threading.RLock();origin=time.monotonic();current={'case':'setup'};cases=[];finished={};receipts={};entries={}
def emit(event,**kw):
    with lock:
        with open(EVENTS,'a') as f:f.write(json.dumps(dict(phase=phase,case=current['case'],event=event,at=round(time.monotonic()-origin,3),thread=threading.current_thread().name,**kw),default=str)+'\n')
def label(path):
    if not path:return ''
    if '/ad.mp4' in path or '/long-ad.mp4' in path:return 'ad'
    if '/case/' in path:return path.split('/case/',1)[1].split('?',1)[0]
    return 'other'
def snapshot():
    p=xbmc.Player();playing=p.isPlayingVideo();s={'playing':playing,'paused':xbmc.getCondVisibility('Player.Paused')}
    if playing:
        for name,fn in [('file',lambda:label(p.getPlayingFile())),('time',p.getTime),('duration',p.getTotalTime)]:
            try:s[name]=fn()
            except Exception:s[name]=None
    return s
try:
    emit('lab-start',fixture=True,production_requests=False)
    config=json.load(open(ROOT+'/lab-config.json'));xbmc.executebuiltin('StopScript(%s)'%config['stock_service_path']);xbmc.sleep(8000)
    sys.path.insert(0,ROOT+'/original');import smart_ads as smart;import ads_vast as vast
    emit('module-hashes',hashes={n:hashlib.sha256(open(ROOT+'/original/'+n,'rb').read()).hexdigest() for n in ('smart_ads.py','ads_vast.py','ads_regra.py','vast_live.py','live_return.py')},rejected_module_present=os.path.exists(ROOT+'/original/vast_lifecycle.py'))
    original_fetch=vast.baixar
    def fetch(url,*args,**kwargs):
        if url==vast.VAST_TAG_PADRAO:
            name=current['case'];emit('vast-request',server='local-fixture',paused=xbmc.getCondVisibility('Player.Paused'))
            response=original_fetch('http://10.0.2.2:18765/fixture.vast?case='+name,*args,**kwargs)
            emit('vast-response',bytes=len(response) if response is not None else None,paused=xbmc.getCondVisibility('Player.Paused'));return response
        if not url.startswith('http://10.0.2.2:18765/'):raise RuntimeError('Non-fixture request rejected')
        return original_fetch(url,*args,**kwargs)
    vast.baixar=fetch;smart._ads_vast=lambda:vast
    metadata=vast._vast_tracking_metadata
    def creative(*a,**kw):
        ad=metadata(*a,**kw);emit('creative-selected',duration=ad.get('duracao'),available=bool(ad.get('url')));return ad
    vast._vast_tracking_metadata=creative
    original_send=vast._vast_tracking_send
    def send(ad,event,urls,*a,**kw):
        emit('tracking-dispatch',name=event,position=kw.get('position'),creative_duration=ad.get('duracao'));return original_send(ad,event,urls,*a,**kw)
    vast._vast_tracking_send=send
    original_exhibit=vast.exibir_e_devolver
    def exhibit(*a,**kw):
        name=current['case'];emit('exhibit-enter')
        result=original_exhibit(*a,**kw)
        receipt={k:v for k,v in result.items() if k not in ('anuncio','url_anuncio')};receipts[name]=receipt;emit('exhibit-return',receipt=receipt);return result
    vast.exibir_e_devolver=exhibit
    class NativeObserver(xbmc.Player):
        def onAVStarted(self):emit('native-av')
        def onPlayBackEnded(self):emit('native-ended')
        def onPlayBackStopped(self):emit('native-stopped')
        def onPlayBackError(self):emit('native-error')
    observer=NativeObserver()
    def log(message,*args):
        for prefix,event in [('[SmartAdsLiveReturn] ','live-return'),('[SmartAdsLive] ','live-observer')]:
            if message.startswith(prefix):emit(event,data=json.loads(message[len(prefix):]));return
        if '[SmartAds] sem anuncio:' in message:emit('eligibility-rejected',reason=message)
    monitor=smart.iniciar_monitor(log=log)
    if monitor is None or smart.motor_anuncio()[0]!=smart.MOTOR_VAST or smart.vip_ativo():raise RuntimeError('Native monitor not eligible; no override')
    original_cycle=monitor._ciclo_vast
    def cycle(*a,**kw):
        name=current['case'];entries[name]=entries.get(name,0)+1;emit('cycle-enter')
        try:return original_cycle(*a,**kw)
        except Exception as error:emit('cycle-exception',error=type(error).__name__);raise
        finally:
            finished[name]=True;emit('cycle-final',em_vast=monitor._em_vast,lock_held=monitor._vast_lock.locked())
    monitor._ciclo_vast=cycle  # observation only, delegates intact bound method
    xbmc.executebuiltin('Dialog.Close(all,true)')
    sequence=([('vod','ok'),('live','ok')]*5 if phase==1 else [('vod','ok'),('live','ok'),('vod','player404'),('vod','ok'),('live','timeout'),('live','ok'),('vod','nofill'),('vod','ok'),('live','http503'),('live','ok')])
    for number,(kind,mode) in enumerate(sequence,1):
        deadline=time.monotonic()+210
        while monitor._em_vast and time.monotonic()<deadline:xbmc.sleep(100)
        if monitor._em_vast:raise RuntimeError('Prior worker active; cannot advance label/content')
        xbmc.Player().stop();xbmc.sleep(600)
        name='p%d-%02d-%s'%(phase,number,mode);current['case']=name
        route='http://10.0.2.2:18765/case/'+name+('/live.m3u8' if kind=='live' else '/vod.mp4')
        emit('content-request',number=number,kind=kind,fixture_mode=mode,route=label(route))
        item=xbmcgui.ListItem(name,path=route);item.getVideoInfoTag().setMediaType('video');item.setProperty('http-reconnect','true')
        playlist=xbmc.PlayList(xbmc.PLAYLIST_VIDEO);playlist.clear();playlist.add(route,item)
        xbmc.executebuiltin('PlayerControl(RepeatOne)' if kind=='live' else 'PlayerControl(RepeatOff)');xbmc.Player().play(playlist)
        deadline=time.monotonic()+210;released=False
        while time.monotonic()<deadline:
            if finished.get(name) and not monitor._em_vast and not monitor._vast_lock.locked():
                xbmc.sleep(1500)
                if not monitor._em_vast:released=True;break
            xbmc.sleep(100)
        result={'case':name,'number':number,'kind':kind,'mode':mode,'entered':bool(entries.get(name)),'cycle_entries':entries.get(name,0),'released':released,'receipt':receipts.get(name,{}),'final_snapshot':snapshot(),'em_vast':monitor._em_vast,'lock_held':monitor._vast_lock.locked()}
        cases.append(result);emit('case-observed',result=result)
        if not released:raise RuntimeError('Cycle not released; no next case permitted')
    emit('phase-finished',cases=len(cases));result={'status':'native-restored-phase-recorded','phase':phase,'cases':cases,'physical_tested':False,'provider_accounting_verified':False}
except Exception as error:
    emit('lab-error',error=type(error).__name__,trace=traceback.format_exc());result={'status':'native-restored-phase-error','phase':phase,'cases':cases,'error':str(error)}
finally:
    with open(RESULT,'w') as f:json.dump(result,f,indent=2)
