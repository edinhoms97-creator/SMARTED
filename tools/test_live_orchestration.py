#!/usr/bin/env python3
"""Restored original ad rules plus isolated fresh-live orchestration regressions.
Player/clock are CONTROLLED. Only native CI can demonstrate actual playback.
"""
import ast,importlib.util,json,sys,threading,types,unittest
from pathlib import Path
from patch_live_orchestration import transform,BASE_HELPER,CAPTURE,RETURN
from test_live_reopen import Item
ROOT=Path(__file__).resolve().parents[1]
class Harness:
    url='https://channel.test/live.m3u8?token=ORIGINAL|User-Agent=Original&Referer=https%3A%2F%2Fchannel.test'
    def __init__(self,mode='success'):
        self.mode=mode;self.now=0.;self.path=self.url.split('?',1)[0];self.playing=True;self.position=4.;self.players=[];self.calls=[];self.observers=[]
        self.item=Item(self.url);self.items=[self.item];self.pending=False;self.pumped=0;self.native_error=False
        self.monitor=types.SimpleNamespace(sessao=1,ultimo_caminho=self.path,_em_vast=True)
        h=self
        class Player:
            def __init__(self):h.players.append(self)
            def getPlayingFile(self):return h.path
            def isPlayingVideo(self):return h.playing
            def getTime(self):return h.position
            def getPlayingItem(self):return h.item
            def stop(self):
                h.calls.append('stop')
                if h.mode!='release-failure':h.playing=False;h.path=''
            def play(self,playlist):
                h.calls.append(('play',playlist.items[0][0],dict(playlist.items[0][1].props)))
                h.item=playlist.items[0][1];h.pending=True;h.position=0
                if h.mode=='raise':raise RuntimeError('native open rejected')
        class Playlist:
            def __init__(self,*a):self.items=[]
            def getposition(self):return 0
            def __getitem__(self,i):return h.items[i]
            def clear(self):h.calls.append('clear')
            def add(self,route,item):self.items.append((route,item));h.calls.append('add')
        def sleep(ms):
            h.now+=ms/1000.;h.pumped+=1
            if h.pending:
                h.pending=False
                h.path=h.url.split('?',1)[0];h.playing=True
                if h.mode=='error':
                    h.playing=False;h.path=''
                    for p in list(h.players):
                        if hasattr(p,'onPlayBackError'):p.onPlayBackError()
                    return
                for p in list(h.players):
                    if hasattr(p,'onAVStarted'):p.onAVStarted()
            if h.playing:h.position+=ms/1000.
        self.kodi=types.SimpleNamespace(Player=Player,PlayList=Playlist,PLAYLIST_VIDEO=1,sleep=sleep,
             getInfoLabel=lambda label:('320' if 'width' in label else 'h264') if mode!='loading-only' else '')
        self.logs=[]
        saved={k:sys.modules.get(k) for k in ('xbmc','xbmcgui','vast_live','smart_ads')}
        sys.modules.update(xbmc=self.kodi,xbmcgui=types.SimpleNamespace(ListItem=Item),smart_ads=types.SimpleNamespace(monitor=lambda:self.monitor))
        try:
            spec=importlib.util.spec_from_file_location('vast_live',BASE_HELPER);v=importlib.util.module_from_spec(spec);sys.modules['vast_live']=v;spec.loader.exec_module(v)
            spec=importlib.util.spec_from_file_location('live_return',ROOT/'android-build/live-orchestration/live_return.py');self.live=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.live)
            # Imports from methods happen later; keep fixed module references.
            self.live._matches=v._matches
            self.live._monitor=lambda:self.monitor
        finally:
            for k,v in saved.items():
                if v is None:sys.modules.pop(k,None)
                else:sys.modules[k]=v
    def cycle(self):
        saved=self.live.capture({'ao_vivo':True,'caminho':self.path,'posicao':88.},self.logs.append)
        self.path='https://ad.test/ad.mp4';self.playing=False
        result=[]
        def worker():result.append(self.live.reopen(saved,self.path,log=self.logs.append,agora=lambda:self.now))
        t=threading.Thread(target=worker);t.start();t.join(3)
        if t.is_alive():raise AssertionError('worker blocked')
        return result[0]

def original_monitor():
    source=json.loads((ROOT/'tools/fixtures/live-vast-current-contracts.json').read_text())['MonitorPreRoll']
    env={'_BasePlayer':object,'threading':threading}
    exec(source,env)
    monitor=env['MonitorPreRoll']()
    monitor._garantir_player_tela_cheia=lambda:None
    monitor._retomada=lambda:None
    monitor._vigiar_imagem=lambda path:None
    events=[]
    env.update(_normalizar_caminho_chave=lambda path:path.split('?')[0],_chave_conteudo=lambda path:path,
        _e_video=lambda player:True,time=types.SimpleNamespace(monotonic=lambda:10.),
        xbmc=types.SimpleNamespace(getInfoLabel=lambda label:''),
        ads_regra=types.SimpleNamespace(concluir_anuncio=lambda:None),
        mostrar_preroll=lambda *a,**kw:events.append(kw['caminho']))
    return monitor,env,events

class Tests(unittest.TestCase):
    def test_three_fresh_cycles_no_monitor_mutation_and_one_preserved_url_open(self):
        for _ in range(3):
            h=Harness();before=dict(vars(h.monitor));self.assertTrue(h.cycle())
            self.assertEqual(before,vars(h.monitor))
            self.assertFalse(hasattr(h.live,'monitor_event'))
            plays=[c for c in h.calls if isinstance(c,tuple)]
            self.assertEqual(len(plays),1);self.assertEqual(plays[0][1],h.url)
            self.assertLess(h.calls.index('stop'),h.calls.index(plays[0]))
            self.assertEqual(plays[0][2]['http-reconnect'],'true')
            self.assertEqual(plays[0][2]['inputstream'],'inputstream.adaptive')
            self.assertGreaterEqual(h.position,.5)
    def test_original_monitor_suppresses_only_active_operation_then_ad_on_different_channel(self):
        m,env,ads=original_monitor();m._caminho=lambda:'channel-a/live.m3u8'
        m._em_vast=True;m.onPlayBackStarted();m.onAVStarted();m.onPlay()
        self.assertEqual(ads,[]);self.assertEqual(m.sessao,0)
        # EXACT original _ciclo_vast finally, not a new token/skip policy.
        m._em_vast=False;m._ate_ignorar_volta_vast=28.;m._volta_vast_chave='channel-a/live.m3u8'
        m.onPlayBackStarted();m.onAVStarted();self.assertEqual(ads,[])
        m._caminho=lambda:'channel-b/live.m3u8';m.onPlayBackStarted();m.onAVStarted()
        self.assertEqual(ads,['channel-b/live.m3u8']);self.assertEqual(m._ate_ignorar_volta_vast,0.)
    def test_without_live_operation_normal_vod_ad_decision_uses_original_monitor(self):
        m,env,ads=original_monitor();m._caminho=lambda:'movie.mp4';m.onPlayBackStarted();m.onAVStarted()
        self.assertEqual(ads,['movie.mp4']);self.assertEqual(m.sessao,1)
    def test_no_expansion_of_existing_18s_return_window_and_no_monitor_hook_dependency(self):
        source=transform(BASE_HELPER.read_text())
        self.assertEqual(source.replace(CAPTURE,'',1).replace(RETURN,'',1),BASE_HELPER.read_text())
        helper=(ROOT/'android-build/live-orchestration/live_return.py').read_text()
        self.assertNotIn('_live_reopen_token',helper);self.assertNotIn('monitor_event',helper)
        self.assertNotIn('_ate_ignorar_volta_vast',helper);self.assertNotIn('_ultima_sessao',helper)
    def test_no_video_loading_is_failure_one_play_no_retry(self):
        h=Harness('loading-only');self.assertFalse(h.cycle())
        self.assertEqual(sum(isinstance(c,tuple) for c in h.calls),1)
    def test_native_errors_and_exceptions_logged_not_success(self):
        for mode in ('error','raise'):
            h=Harness(mode);self.assertFalse(h.cycle())
            self.assertTrue(any('error' in line for line in h.logs))
    def test_capture_import_or_runtime_failure_cannot_prevent_original_ad_request(self):
        for failure in ('import','capture'):
            calls=[];saved=sys.modules.get('live_return')
            fake=types.SimpleNamespace(capture=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('capture failed')))
            sys.modules['live_return']=None if failure=='import' else fake
            try:
                node=next(n for n in ast.parse(transform(BASE_HELPER.read_text())).body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver_live')
                vast=types.SimpleNamespace(exibir=lambda **kw:(calls.append('original-exibir') or {'motivo':'no-fill'}),_player_tocando_video=lambda:True)
                env={'threading':threading,'_SESSION_LOCK':threading.Lock(),'_live_event':lambda *a,**kw:None}
                exec(compile(ast.Module(body=[node],type_ignores=[]),'<live-wrapper>','exec'),env)
                results=[];t=threading.Thread(target=lambda:results.append(env['exibir_e_devolver_live'](vast,{'caminho':'live.m3u8'})))
                t.start();t.join(2);self.assertEqual(calls,['original-exibir']);self.assertEqual(results,[{'motivo':'no-fill'}])
            finally:
                if saved is None:sys.modules.pop('live_return',None)
                else:sys.modules['live_return']=saved
    def test_reproduce_rejected_97e16a6_capture_failure_prevents_request(self):
        from patch_live_reopen import live_transform
        node=next(n for n in ast.parse(live_transform(BASE_HELPER.read_text())).body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver_live')
        calls=[];errors=[];saved=sys.modules.get('live_reopen')
        sys.modules['live_reopen']=types.SimpleNamespace(capture=lambda *a,**kw:(_ for _ in ()).throw(RuntimeError('capture failure')),reopen=lambda *a,**kw:True)
        try:
            vast=types.SimpleNamespace(exibir=lambda **kw:calls.append('request'))
            env={'threading':threading,'_SESSION_LOCK':threading.Lock()}
            exec(compile(ast.Module(body=[node],type_ignores=[]),'<rejected-wrapper>','exec'),env)
            def worker():
                try:env['exibir_e_devolver_live'](vast,{'caminho':'live.m3u8'})
                except Exception as error:errors.append(type(error).__name__)
            t=threading.Thread(target=worker);t.start();t.join(2)
            self.assertEqual(calls,[]);self.assertEqual(errors,['RuntimeError'])
        finally:
            if saved is None:sys.modules.pop('live_reopen',None)
            else:sys.modules['live_reopen']=saved

    def test_refuse_fresh_open_if_original_cycle_is_not_active(self):
        h=Harness();h.monitor._em_vast=False;self.assertFalse(h.cycle())
        self.assertFalse(any(isinstance(c,tuple) for c in h.calls))

if __name__=='__main__':unittest.main()
