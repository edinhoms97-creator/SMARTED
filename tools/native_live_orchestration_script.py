"""Runs INSIDE real Kodi on disposable emulator only. No APK patch.

Native player/callbacks and original APK modules; local known-duration creative
and controlled live/VOD content. Not a reproduction on user's channels/device.
"""
import hashlib,json,os,sys,threading,time,traceback
import xbmc,xbmcgui
ROOT=os.path.dirname(os.path.abspath(__file__))
EVENTS=ROOT+'/events.jsonl'
RESULT=ROOT+'/result.json'
# A repeated ExecuteAddon request must not create duplicate monitors/cycles.
window=xbmcgui.Window(10000)
if window.getProperty('smarted.native.lab.running')=='1':
    raise SystemExit
window.setProperty('smarted.native.lab.running','1')
lock=threading.RLock();origin=time.monotonic();context={'cycle':'setup'};cycles=[]

def label(path):
    if not path:return ''
    if 'ad.mp4' in path:return 'lab-ad'
    if 'next-live.m3u8' in path:return 'lab-live-next'
    if 'live.m3u8' in path:return 'lab-live'
    if 'content.mp4' in path:return 'lab-vod'
    return 'other'

def snapshot():
    try:
        p=xbmc.Player()
        return {'file':label(p.getPlayingFile()),'playing':p.isPlayingVideo(),'position':round(p.getTime(),3),'duration':round(p.getTotalTime(),3),'paused':xbmc.getCondVisibility('Player.Paused')}
    except Exception as e:return {'snapshot_error':type(e).__name__}

def emit(event,**fields):
    with lock:
        row=dict(at=round(time.monotonic()-origin,3),cycle=context['cycle'],event=event,thread=threading.current_thread().name,**fields)
        with open(EVENTS,'a') as f:f.write(json.dumps(row,default=str)+'\n')

try:
    emit('lab-start',fixture=True,production_requests=False)
    config=json.load(open(ROOT+'/lab-config.json'))
    # Never SendMsg(wait=True) while the native application thread may need
    # the interpreter lock to stop another Python invoker. Also avoid the
    # stock addon's ambiguous service.py + check.py extension selection.
    emit('stock-service-stop-request',mode='asynchronous',library=os.path.basename(config['stock_service_path']))
    xbmc.executebuiltin('StopScript(%s)'%config['stock_service_path'])
    emit('stock-service-stop-posted')
    xbmc.sleep(8000)
    emit('stock-service-stop-wait-finished')
    sys.path.insert(0,ROOT+'/original')
    import smart_ads as smart
    import ads_vast as vast
    import ao_vivo
    emit('modules',hashes={name:hashlib.sha256(open(ROOT+'/original/'+name,'rb').read()).hexdigest() for name in ('smart_ads.py','ads_vast.py','ao_vivo.py')})
    original_builtin=xbmc.executebuiltin
    def builtin(command,*a,**kw):
        if any(x in command for x in ('PlayMedia','PlayerControl','Pause','Stop')):
            emit('builtin',command=command.split('(',1)[0],target=label(command),snapshot=snapshot(),stack=[os.path.basename(x.filename)+':'+x.name+':'+str(x.lineno) for x in traceback.extract_stack(limit=7)[:-1]])
        return original_builtin(command,*a,**kw)
    xbmc.executebuiltin=builtin
    original_fetch=vast.baixar
    def fetch(url,*a,**kw):
        if url==vast.VAST_TAG_PADRAO:
            cycle=context['cycle'];base='http://10.0.2.2:18765'
            emit('fixture-vast-download',provider_contacted=False)
            tracks=''.join('<Tracking event="%s">%s/pixel/%s?cycle=%s</Tracking>'%(e,base,e,cycle) for e in ('start','firstQuartile','midpoint','thirdQuartile','complete','skip'))
            return ('<VAST version="3.0"><Ad id="native-lab"><InLine><AdSystem>LOCAL LAB</AdSystem><AdTitle>24 seconds</AdTitle><Impression>'+base+'/pixel/impression?cycle='+cycle+'</Impression><Creatives><Creative><Linear><Duration>00:00:24</Duration><TrackingEvents>'+tracks+'</TrackingEvents><MediaFiles><MediaFile type="video/mp4" width="320" height="180">'+base+'/ad.mp4?cycle='+cycle+'</MediaFile></MediaFiles></Linear></Creative></Creatives></InLine></Ad></VAST>').encode()
        if not url.startswith('http://10.0.2.2:18765/'):
            emit('blocked-nonlab-request');return None
        return original_fetch(url,*a,**kw)
    vast.baixar=fetch
    smart._ads_vast=lambda:vast
    original_send=vast._vast_tracking_send
    def send(ad,event,urls,*a,**kw):
        emit('tracking-dispatch',name=event,snapshot=snapshot())
        return original_send(ad,event,urls,*a,**kw)
    vast._vast_tracking_send=send
    original_restore=vast.restaurar
    def restore(*a,**kw):
        emit('restore-request',snapshot=snapshot(),stack=[os.path.basename(x.filename)+':'+x.name+':'+str(x.lineno) for x in traceback.extract_stack(limit=7)[:-1]])
        result=original_restore(*a,**kw);emit('restore-return',confirmed=result,snapshot=snapshot());return result
    vast.restaurar=restore
    completed={}
    original_exhibit=vast.exibir_e_devolver
    def exhibit(*a,**kw):
        cycle=context['cycle'];emit('vast-cycle-enter',snapshot=snapshot())
        try:
            result=original_exhibit(*a,**kw)
            emit('vast-cycle-return',receipt={k:v for k,v in result.items() if k not in ('url_anuncio','anuncio')},snapshot=snapshot())
            completed[cycle]=result;return result
        except Exception as e:
            emit('vast-cycle-exception',error=type(e).__name__,trace=traceback.format_exc());raise
    vast.exibir_e_devolver=exhibit
    watched={'onPlayBackStopped','onPlayBackEnded','onPlayBackError','onAVStarted','onPlayBackStarted','_disparar','_ciclo_vast','_tocar_de_novo','vigiar'}
    def profile(frame,event,arg):
        if event=='return' and frame.f_code.co_name=='onAVStarted' and frame.f_code.co_filename.endswith('/vast_live.py'):
            local=frame.f_locals
            def fixture_value(value):
                return str(value) if str(value).startswith('http://10.0.2.2:18765/') else '<not-fixture>'
            emit('live-bind-diagnostic',expected=fixture_value(local.get('expected')),actual=fixture_value(local.get('path')),
                 playing=local.get('playing'),active=getattr(local.get('self'),'active',None),owned=getattr(local.get('self'),'owned',None))
        if event=='return' and frame.f_code.co_name in ('reproduzir','reproduzir_live') and ROOT+'/original/' in frame.f_code.co_filename:
            observer=frame.f_locals.get('observer')
            emit('ad-playback-return',receipt={k:v for k,v in (arg or {}).items() if k not in ('url_anuncio','anuncio')} if isinstance(arg,dict) else None,
                 observer_flags={n:getattr(observer,n,None) for n in ('active','ended','stopped','failed')},
                 last_position=frame.f_locals.get('last_position'),reason=frame.f_locals.get('reason'),
                 exit_line=frame.f_lineno,snapshot=snapshot())
            return
        if event=='return' and frame.f_code.co_name=='_aguardar_anuncio_tocar' and ROOT+'/original/' in frame.f_code.co_filename:
            emit('ad-start-wait-return',accepted=arg,previous_file=label(frame.f_locals.get('anterior','')),
                 last_checked_file=label(frame.f_locals.get('atual','')),snapshot=snapshot())
            return
        if event!='call' or frame.f_code.co_name not in watched:return
        filename=frame.f_code.co_filename
        if ROOT+'/original/' not in filename:return
        self=frame.f_locals.get('self')
        fields={'function':frame.f_code.co_name,'module':os.path.basename(filename),'owner':type(self).__name__ if self is not None else 'module','snapshot':snapshot()}
        if self is not None:
            fields['flags']={n:getattr(self,n,None) for n in ('active','ended','stopped','failed','_em_vast')}
        emit('callback-or-owner-call',**fields)
    sys.setprofile(profile);threading.setprofile(profile)
    class NativeObserver(xbmc.Player):
        def onPlayBackStarted(self):emit('native-started',snapshot=snapshot())
        def onAVStarted(self):emit('native-av-started',snapshot=snapshot())
        def onPlayBackStopped(self):emit('native-stopped',snapshot=snapshot())
        def onPlayBackEnded(self):emit('native-ended',snapshot=snapshot())
        def onPlayBackError(self):emit('native-error',snapshot=snapshot())
        def onPlayBackPaused(self):emit('native-paused',snapshot=snapshot())
        def onPlayBackResumed(self):emit('native-resumed',snapshot=snapshot())
    observer=NativeObserver()
    monitor=smart.iniciar_monitor(log=lambda message,*a:emit('original-log',message=message.replace(vast.VAST_TAG_PADRAO,'<production-tag>')[:240]))
    emit('monitor-ready',created=monitor is not None,engine=smart.motor_anuncio()[0],vip=smart.vip_ativo())
    if monitor is None or smart.motor_anuncio()[0]!=smart.MOTOR_VAST or smart.vip_ativo():raise RuntimeError('Original monitor not eligible in lab; no override applied')
    original_builtin('Dialog.Close(all,true)')
    for cycle,media in [('vod-before','content.mp4'),('live-1','live.m3u8'),('live-2','live.m3u8'),('live-3','live.m3u8'),('later-channel','next-live.m3u8'),('vod-after','content.mp4')]:
        context['cycle']=cycle;emit('content-request',media=media)
        route='http://10.0.2.2:18765/%s?cycle=%s'%(media,cycle)
        if media.endswith('live.m3u8'):
            # Match the original Brazuca playlist() live hand-off shape.
            item=xbmcgui.ListItem(cycle,path=route)
            item.setProperty('http-reconnect','true');item.setProperty('ForceResolvePlugin','true')
            item.getVideoInfoTag().setMediaType('video')
            playlist=xbmc.PlayList(xbmc.PLAYLIST_VIDEO);playlist.clear();playlist.add(route,item)
            emit('content-native-playlist-request',entries=1,repeat='RepeatOne as original channel playlist')
            xbmc.Player().play(playlist);builtin('PlayerControl(RepeatOne)')
        else:
            original_builtin('PlayMedia("%s")'%route)
        deadline=time.monotonic()+85;thresholds=set()
        while time.monotonic()<deadline:
            current=snapshot()
            if current.get('file')=='lab-ad':
                for threshold in (0,6,12,18):
                    if current.get('position',-1)>=threshold and threshold not in thresholds:
                        emit('native-position-milestone',seconds=threshold,snapshot=current);thresholds.add(threshold)
            if cycle in completed:
                xbmc.sleep(800);break
            xbmc.sleep(100)
        receipt=completed.get(cycle)
        cycles.append({'cycle':cycle,'native_milestones':sorted(thresholds),'receipt':{k:v for k,v in (receipt or {}).items() if k not in ('url_anuncio','anuncio')},'finished':receipt is not None,'after':snapshot()})
        emit('cycle-observed',result=cycles[-1])
        if cycle!='live-3':
            xbmc.Player().stop();xbmc.sleep(800)
    emit('lab-finished')
    result={'status':'native-lab-cycles-recorded','cycles':cycles,'real_native_playback':True,'user_catalog_or_provider_validation':False,'correction_applied':False}
except Exception as e:
    emit('lab-exception',error=type(e).__name__,trace=traceback.format_exc())
    result={'status':'native-lab-error','error':type(e).__name__+': '+str(e),'cycles':cycles,'trace':traceback.format_exc()}
finally:
    sys.setprofile(None);threading.setprofile(None)
    with open(RESULT,'w') as f:json.dump(result,f,indent=2)
    window.clearProperty('smarted.native.lab.running')
