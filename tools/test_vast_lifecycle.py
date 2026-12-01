#!/usr/bin/env python3
"""Queued callbacks and prolonged lifecycle tests. CONTROLLED, not native proof."""
import ast,importlib.util,json,os,sys,threading,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from patch_vast_lifecycle import playback,smart,vast,live
from test_vast_three_changes import definitions
ROOT=Path(__file__).resolve().parents[1]

def load_helper():
    old=sys.modules.get('xbmc');sys.modules['xbmc']=types.SimpleNamespace()
    try:
        spec=importlib.util.spec_from_file_location('vast_lifecycle',ROOT/'android-build/vast-lifecycle/vast_lifecycle.py')
        m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
    finally:
        if old is None:sys.modules.pop('xbmc',None)
        else:sys.modules['xbmc']=old

def simulation(patched=True, mode='ended'):
    source=json.loads((ROOT/'docs/evidence/native-complete/source-contract.json').read_text())['modules']['ads_vast.py']['selected']['reproduzir']['source']
    source=playback(source) if patched else source
    state={'now':0.,'path':'other-content' if mode=='foreign' else 'ad.mp4','playing':True,'observers':[],'callbacks':[]};sent=[]
    class Player:
        def __init__(self):state['observers'].append(self)
    def sleep(seconds,pump):
        state['now']+=seconds
        if state['now']>=.2 and 'av' not in state['callbacks']:
            state['callbacks'].append('av')
        if state['now']>=4 and 'terminal' not in state['callbacks']:
            state['playing']=False;state['callbacks'].append('terminal')
        if pump:
            for obs in list(state['observers']):
                if 'av' in state['callbacks'] and not getattr(obs,'seen_av',False):
                    obs.seen_av=True
                    if hasattr(obs,'onAVStarted'):obs.onAVStarted()
                if 'terminal' in state['callbacks'] and not getattr(obs,'seen_end',False):
                    obs.seen_end=True
                    if mode=='ended':obs.onPlayBackEnded()
                    elif mode=='error':obs.onPlayBackError()
                    elif mode=='stopped':obs.onPlayBackStopped()
    kodi=types.SimpleNamespace(Player=Player,sleep=lambda ms:sleep(ms/1000.,True))
    helper=load_helper();helper._LOCAL.attempt={'id':1,'log':lambda *a:None}
    old={k:sys.modules.get(k) for k in ('vast_lifecycle','vast_live')}
    sys.modules.update(vast_lifecycle=helper,vast_live=types.SimpleNamespace(_matches=lambda a,b:a==b))
    env=dict(TEMPO_MAXIMO_ANUNCIO=45,ESPERA_INICIO=10,TEMPO_TRAVAMENTO_ANUNCIO=6,TEMPO_TELA_PRETA_AUDIO=2.5,
             time=types.SimpleNamespace(sleep=lambda seconds:sleep(seconds,False)),xbmc=kodi,
             _agora=lambda:state['now'],_arquivo_atual=lambda:state['path'] if state['playing'] else '',
             _player_tocando_video=lambda:state['playing'],_aguardar_anuncio_tocar=lambda *a,**kw:True,
             _tocar=lambda *a:True,_vast_tracking_send=lambda ad,event,*a,**kw:sent.append(event),
             _vast_tracking_progress=lambda *a:None,_garantir_tela_cheia=lambda:None,_audio_sem_quadro_video=lambda:False,
             _posicao_e_duracao=lambda:(max(0,state['now']-.2),4.))
    try:
        exec(source,env)
        receipt=env['reproduzir']({'url':'ad.mp4','eventos':{}},tempo_maximo=12)
        return receipt,sent,state
    finally:
        for k,v in old.items():
            if v is None:sys.modules.pop(k,None)
            else:sys.modules[k]=v

class Tests(unittest.TestCase):
    def test_reproduce_worker_callback_loss_before_and_genuine_end_after(self):
        before,_,_=simulation(False);after,sent,state=simulation(True)
        self.assertNotEqual(before['motivo'],'concluido');self.assertEqual(after['motivo'],'concluido')
        self.assertEqual(sent.count('impression'),1);self.assertEqual(sent.count('complete'),1)
        self.assertTrue(all(not o.active for o in state['observers']))
    def test_errors_stops_and_eof_without_ended_never_complete(self):
        for mode in ('error','stopped','eof-only','foreign'):
            receipt,sent,state=simulation(True,mode)
            self.assertNotEqual(receipt['motivo'],'concluido');self.assertNotIn('complete',sent)
            if mode=='foreign':self.assertNotIn('impression',sent)
            self.assertLess(state['now'],13);self.assertTrue(all(not o.active for o in state['observers']))
    def test_30_sequential_mixed_outcomes_and_restart_reset_no_stuck_lock(self):
        for process in range(2):
            h=load_helper();logs=[];calls=[]
            rules=types.SimpleNamespace(registrar_anuncio=lambda *a:calls.append('register'),concluir_anuncio=lambda:calls.append('complete-rule'),cancelar_anuncio=lambda:calls.append('cancel'))
            monitor=types.SimpleNamespace(_vast_lock=threading.Lock(),_em_vast=False)
            env={'android':lambda:False,'_chave_conteudo':lambda p:p,'_normalizar_caminho_chave':lambda p:p,'ads_regra':rules,'_LOCK_OPORTUNIDADE':threading.RLock()}
            for i in range(15):
                mode=i%3
                def opening(*a):
                    if mode==0:h.started();h._LOCAL.attempt['receipt']={'exibido':True,'motivo':'concluido','retomada_confirmada':True};return True
                    if mode==1:raise RuntimeError('network/player test error')
                    h._LOCAL.attempt['receipt']={'exibido':False,'motivo':'vast-sem-criativo'};return False
                env['abrir_anuncio']=opening
                self.assertEqual(h.launch(monitor,env,'preroll',logs.append,'content:'+str(i)),mode==0)
                self.assertFalse(monitor._em_vast);self.assertFalse(monitor._vast_lock.locked());self.assertIsNone(h._LOCAL.attempt)
            self.assertEqual(calls.count('register'),5);self.assertEqual(len([l for l in logs if '"event": "released"' in l]),15)
    def test_thread_start_failure_cannot_leave_em_vast_or_lock_stuck(self):
        from test_live_orchestration import original_monitor
        previous,previous_env,_=original_monitor()
        previous._caminho=lambda:'vod'
        previous_env.update(usar_vast=lambda:True,android=lambda:True)
        with patch.object(threading.Thread,'start',side_effect=RuntimeError('no thread')):
            with self.assertRaises(RuntimeError):previous._disparar('preroll',None)
        self.assertTrue(previous._em_vast, 'baseline must reproduce the stuck flag')
        h=load_helper();m=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock());logs=[]
        env={'android':lambda:True,'_chave_conteudo':lambda p:p,'ads_regra':types.SimpleNamespace(cancelar_anuncio=lambda:None)}
        with patch.object(h.threading.Thread,'start',side_effect=RuntimeError('no thread')):
            self.assertFalse(h.launch(m,env,'preroll',logs.append,'vod'))
        self.assertFalse(m._em_vast);self.assertFalse(m._vast_lock.locked());self.assertTrue(any('thread-start-failed' in l for l in logs))
    def test_duplicate_requests_nonblocking_and_no_second_ad(self):
        h=load_helper();m=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock());m._vast_lock.acquire()
        self.assertFalse(h.launch(m,{},'preroll',None,'vod'));m._vast_lock.release()
        with h._EXHIBIT_LOCK:
            self.assertEqual(h.guarded_exhibit(None,lambda **kw:self.fail('duplicate ad'))['motivo'],'vast-ocupado')
    def test_rule_exception_still_releases_and_next_attempt_runs(self):
        h=load_helper();m=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock())
        rules=types.SimpleNamespace(cancelar_anuncio=lambda:(_ for _ in ()).throw(OSError('profile unavailable')))
        env={'android':lambda:False,'_chave_conteudo':lambda p:p,'ads_regra':rules,'_LOCK_OPORTUNIDADE':threading.RLock(),'abrir_anuncio':lambda *a:False}
        for _ in range(3):
            self.assertFalse(h.launch(m,env,'preroll',None,'vod'));self.assertFalse(m._em_vast);self.assertFalse(m._vast_lock.locked())
    def test_restore_only_once_and_no_old_window_on_no_fill(self):
        h=load_helper();h._LOCAL.attempt={'id':1,'log':lambda *a:None};calls=[]
        self.assertTrue(h.restore_once(lambda:calls.append(1) or True));self.assertFalse(h.restore_once(lambda:calls.append(2) or True));self.assertEqual(calls,[1])
    def test_no_fill_network_parse_and_timeout_are_distinct(self):
        h=load_helper();h._LOCAL.attempt={'id':1,'log':lambda *a:None}
        h.fetch_result('no-linear-creative');self.assertEqual(h.classify({'motivo':'vast-sem-criativo'}),'no-fill')
        h.fetch_result('parse-error');self.assertEqual(h.classify({'motivo':'vast-sem-criativo'}),'failed')
        h.fetch_result('network-error');self.assertEqual(h.classify({'motivo':'tag-sem-resposta'}),'failed')
        h.fetch_result('timeout');self.assertEqual(h.classify({'motivo':'tag-sem-resposta'}),'timeout')
    def test_async_eligibility_commits_after_native_start_not_worker_launch(self):
        from test_vast_three_changes import Openings,PATCHES,SOURCES
        from patch_vast_lifecycle import edit,exact
        h=load_helper();opening=Openings();env=opening.env
        source=PATCHES['smart_ads.py'](SOURCES['smart_ads.py'])
        source=edit(source,'mostrar_preroll',lambda text:exact(text,'        if disparou and (not forcar):', '        if disparou and (not forcar) and not (usar_vast() and disparar is not None):'))
        definitions(source,env,{'mostrar_preroll'})
        env.update(usar_vast=lambda:True,android=lambda:True,_normalizar_caminho_chave=lambda p:p)
        env['ads_regra'].concluir_anuncio=lambda:None
        registrations=[];original=env['ads_regra'].registrar_anuncio
        def register(*args):registrations.append(args);return original(*args)
        env['ads_regra'].registrar_anuncio=register
        m=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock())
        for i in range(10):
            native=threading.Event();fill=i%2==0
            def ad(*args):
                if not native.wait(2):raise AssertionError('controlled test timed out')
                if fill:h.started()
                h._LOCAL.attempt['receipt']={'exibido':fill,'motivo':'concluido' if fill else 'vast-sem-criativo'}
                return fill
            env['abrir_anuncio']=ad
            before=len(registrations)
            self.assertTrue(env['mostrar_preroll'](caminho='new:'+str(i),sessao=i,disparar=lambda *a:h.launch(m,env,*a,'new:'+str(i))))
            worker=m._vast_worker
            self.assertEqual(len(registrations),before)
            native.set();worker.join(3);self.assertFalse(worker.is_alive())
            self.assertEqual(len(registrations),before+int(fill));self.assertFalse(m._em_vast)
        self.assertEqual(len(registrations),5)

    def test_native_fixture_head_get_and_ranges_identical_for_each_content_alias(self):
        import functools,tempfile,urllib.request
        from http.server import ThreadingHTTPServer
        from kodi_lifecycle_http import LifecycleFixtureHandler
        with tempfile.TemporaryDirectory() as folder:
            for name in ('content.mp4','live.m3u8','live0.ts'):Path(folder,name).write_bytes(b'known fixture bytes')
            class Quiet(LifecycleFixtureHandler):
                def log_message(self,*args):pass
            server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=folder))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                for name in ('vod.mp4','live.m3u8','live0.ts'):
                    url='http://127.0.0.1:%d/case/p1-03-ok/%s'%(server.server_port,name)
                    with urllib.request.urlopen(urllib.request.Request(url,method='HEAD')) as head:
                        self.assertEqual(head.status,200);self.assertEqual(int(head.headers['Content-Length']),19)
                        self.assertEqual(head.read(),b'')
                    with urllib.request.urlopen(url) as get:self.assertEqual(get.read(),b'known fixture bytes')
                    with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=2-5'})) as part:
                        self.assertEqual(part.status,206);self.assertEqual(part.read(),b'own ')
            finally:server.shutdown();server.server_close();thread.join(2)

    def test_patch_scope_and_last_delivered_transform_contract(self):
        if os.environ.get('VAST_LIFECYCLE_TEST_APK'):
            with zipfile.ZipFile(os.environ['VAST_LIFECYCLE_TEST_APK']) as z:
                for name, transform in [('smart_ads.py',smart),('ads_vast.py',vast),('vast_live.py',live)]:
                    transform(z.read('assets/addons/service.smarted.bootstrap/'+name).decode())
            return
        from patch_live_callbacks import transform as callback_route
        from patch_live_orchestration import transform as return_route
        smart((ROOT/'.cache/live-vod-smart_ads.py').read_text()) if (ROOT/'.cache/live-vod-smart_ads.py').exists() else None
        source=(ROOT/'.cache/live-vod-ads_vast.py')
        if source.exists():vast(callback_route(source.read_text()))
        live(return_route((ROOT/'android-build/live-callback/vast_live.py').read_text()))

if __name__=='__main__':unittest.main()
