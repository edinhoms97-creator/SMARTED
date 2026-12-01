#!/usr/bin/env python3
"""Controlled external-player tests; never imports or patches VAST modules."""
import ast,hashlib,json,os,types,unittest,threading
from unittest.mock import patch
from pathlib import Path
SOURCE=Path(os.environ.get('EXTERNAL_REFERENCE_SOURCE','.cache/vast-external-only/reference/ao_vivo.py'))
EXPECTED='a4bed2804d3d3b9e74462e5cb19aa23b6451b02200e87ab4aa5a09ac607d2a9c'

def load(source,change='',initial_ad=False):
    state={'time':0.,'path':'https://fixture.invalid/channel-a.ts|Header=kept','playing':True,'ad':initial_ad,'effects':[],'image':False,'fallback':False,'session':1,'return_until':0.,'return_key':''}
    class Player:
        def isPlayingVideo(self):return state['playing']
        def getPlayingFile(self):return state['path']
        @property
        def _em_vast(self):return state['ad']
        @property
        def sessao(self):return state['session']
        @property
        def _ate_ignorar_volta_vast(self):return state['return_until']
        @property
        def _volta_vast_chave(self):return state['return_key']
    player=Player()
    def sleep(seconds):
        state['time']+=seconds
        if change=='vod':state['path']='https://fixture.invalid/movie.mp4';state['session']+=1
        elif change=='channel':state['path']='https://fixture.invalid/channel-b.ts';state['session']+=1
        elif change=='stop':state['playing']=False
        elif change=='ad':state['ad']=True;state['path']='https://fixture.invalid/ad.mp4'
    class ClockEvent:
        def __init__(self):self.flag=False
        def set(self):self.flag=True
        def is_set(self):return self.flag
        def wait(self,seconds):
            if not self.flag:sleep(seconds)
            return self.flag
    tree=ast.parse(source);env={'_vigia_threading':types.SimpleNamespace(RLock=threading.RLock,Event=ClockEvent)}
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef,ast.Assign))],type_ignores=[]),'<external-only>','exec'),env)
    real_open=env['_tocar_de_novo']
    def mark(log):state['effects'].append('persist');state['fallback']=True
    def open_channel(path,_vigia=None):
        action=lambda:state['effects'].append(('play',path)) or True
        return env['_vigia_acao'](_vigia,action) if '_vigia_acao' in env else action()
    env.update(time=types.SimpleNamespace(time=lambda:state['time'],sleep=sleep),xbmc=types.SimpleNamespace(LOGWARNING=2,executebuiltin=lambda cmd:state['effects'].append(('native',cmd))),
        eh_ao_vivo=lambda path:path.endswith('.ts') or '.ts|' in path,tem_imagem=lambda:state['image'],tem_audio=lambda:True,
        fallback_ligado=lambda:state['fallback'],aplicar_fallback=lambda log:state['effects'].append('surface-setting'),
        marcar_fallback=mark,_tocar_de_novo=open_channel,_real_tocar_de_novo=real_open)
    return env,player,state

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=SOURCE.read_text();assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==EXPECTED
        from patch_external_live_ownership import transform
        cls.fixed=transform(cls.original)
    def run_case(self,fixed=True,change='',initial_ad=False):
        env,p,state=load(self.fixed if fixed else self.original,change,initial_ad)
        original=state['path'];result=env['vigiar'](p,original,espera=2);return result,state,original
    def test_proven_original_old_channel_reopens_over_new_channel(self):
        result,state,old=self.run_case(False,'channel');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_proven_original_old_channel_reopens_over_vod(self):
        result,state,old=self.run_case(False,'vod');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_proven_original_watcher_can_interrupt_ad(self):
        result,state,old=self.run_case(False,'ad');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_new_channel_not_replaced(self):
        result,state,_=self.run_case(True,'channel');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_vod_not_replaced(self):
        result,state,_=self.run_case(True,'vod');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_ad_cycle_not_interrupted(self):
        for change in ('ad',''):
            result,state,_=self.run_case(True,change,initial_ad=not change);self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_stop_ends_watcher(self):
        result,state,_=self.run_case(True,'stop');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_existing_no_image_policy_not_replaced(self):
        for fixed in (False,True):
            result,state,old=self.run_case(fixed);self.assertEqual(result,'reaberto');self.assertEqual(state['effects'],['surface-setting','persist',('play',old)])
    def test_visible_channel_never_reopened(self):
        env,p,state=load(self.fixed);state['image']=True;self.assertEqual(env['vigiar'](p,state['path']), 'ok');self.assertEqual(state['effects'],[])
    def test_vod_initial_ignored(self):
        env,p,state=load(self.fixed);state['path']='https://fixture.invalid/movie.mp4';self.assertEqual(env['vigiar'](p,state['path']), 'ignorado');self.assertEqual(state['effects'],[])
    def test_after_restart_and_consecutive_recovery(self):
        for _ in range(5):
            result,state,old=self.run_case(True);self.assertEqual(sum(isinstance(x,tuple) and x[0]=='play' for x in state['effects']),1)
        env,p,state=load(self.fixed);state['fallback']=True;self.assertEqual(env['vigiar'](p,state['path'],espera=2),'sem-imagem');self.assertEqual(state['effects'],[])
    def test_failure_and_future_attempt_external_only(self):
        env,p,state=load(self.fixed);env['_tocar_de_novo']=lambda path,**kwargs:False
        self.assertEqual(env['vigiar'](p,state['path'],espera=2),'sem-imagem')
        result,state,_=self.run_case(True);self.assertEqual(result,'reaberto')
    def test_scope_other_functions_exact_ast(self):
        defs=lambda text:{n.name:ast.dump(n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef)}
        a,b=defs(self.original),defs(self.fixed)
        self.assertEqual(set(b)-set(a),{'_vigia_selo','_vigia_encerrar','_vigia_novo','_vigia_valido_sem_lock','_vigia_valido','_vigia_acao'})
        for name,value in a.items():
            if name not in ('vigiar','iniciar','_tocar_de_novo'):self.assertEqual(value,b[name],name)
        self.assertNotIn('import smart_ads',self.fixed);self.assertNotIn('import ads_vast',self.fixed)

    def test_delayed_old_callback_cannot_reopen_A_after_B_even_back_to_A(self):
        env,p,state=load(self.fixed);a=state['path'];old=env['_vigia_novo'](p,a)
        delayed=lambda:env['_real_tocar_de_novo'](a,_vigia=old)
        state['path']='https://fixture.invalid/channel-b.ts';state['session']+=1
        newer=env['_vigia_novo'](p,state['path'])
        state['path']=a;state['session']+=1;latest=env['_vigia_novo'](p,a)
        self.assertFalse(delayed());self.assertTrue(old.cancelado.is_set());self.assertTrue(newer.cancelado.is_set())
        self.assertTrue(env['_vigia_valido'](latest));self.assertEqual(state['effects'],[])
    def test_invalidation_is_permanent_after_ad_flag_clears(self):
        env,p,state=load(self.fixed);token=env['_vigia_novo'](p,state['path']);state['ad']=True
        self.assertFalse(env['_vigia_valido'](token));state['ad']=False
        self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=token));self.assertEqual(state['effects'],[])
    def test_ad_completion_stamp_invalidates_even_if_ad_started_between_polls(self):
        env,p,state=load(self.fixed);token=env['_vigia_novo'](p,state['path'])
        state['return_until']=123.;state['return_key']=state['path']
        self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=token));self.assertEqual(state['effects'],[])
    def test_old_finally_cannot_retire_new_watcher(self):
        env,p,state=load(self.fixed);a=env['_vigia_novo'](p,state['path']);b=env['_vigia_novo'](p,state['path'])
        env['_vigia_encerrar'](a);self.assertTrue(env['_vigia_valido'](b))
    def test_twenty_consecutive_channels_invalidate_all_old_workers_and_callbacks(self):
        env,p,state=load(self.fixed);tokens=[];workers=[]
        class DeferredThread:
            def __init__(self,target,**kwargs):self.target=target;workers.append(self)
            def start(self):pass
        with patch.object(threading,'Thread',DeferredThread):
            for index in range(20):
                state['path']='https://fixture.invalid/channel-%d.ts'%index;state['session']+=1
                env['iniciar'](p,state['path']);tokens.append(env['_VIGIA_ATUAL'])
        self.assertTrue(all(t.cancelado.is_set() for t in tokens[:-1]));self.assertFalse(tokens[-1].cancelado.is_set())
        for worker in workers[:-1]:worker.target()
        self.assertTrue(env['_vigia_valido'](tokens[-1]));self.assertEqual(state['effects'],[])
        state['image']=True;workers[-1].target();self.assertIsNone(env['_VIGIA_ATUAL'])
        self.assertTrue(all(t.cancelado.is_set() for t in tokens))
    def test_thread_start_failure_releases_external_session_only(self):
        env,p,state=load(self.fixed)
        with patch.object(threading.Thread,'start',side_effect=RuntimeError('controlled failure')):
            with self.assertRaises(RuntimeError):env['iniciar'](p,state['path'])
        self.assertIsNone(env['_VIGIA_ATUAL']);self.assertTrue(env['_VIGIA_LOCK'].acquire(False));env['_VIGIA_LOCK'].release()
        self.assertEqual(state['session'],1);self.assertFalse(state['ad'])
    def test_real_python_waiting_worker_is_woken_without_join_on_caller(self):
        env,p,state=load(self.fixed);entered=threading.Event()
        class WakeEvent(threading.Event):
            def wait(self,seconds=None):entered.set();return super().wait(seconds)
        env['_vigia_threading']=types.SimpleNamespace(RLock=threading.RLock,Event=WakeEvent)
        old_thread=env['iniciar'](p,state['path']);self.assertTrue(entered.wait(1))
        state['path']='https://fixture.invalid/channel-b.ts';state['session']+=1
        new_thread=env['iniciar'](p,state['path']);old_thread.join(1)
        self.assertFalse(old_thread.is_alive());env['_vigia_encerrar'](env['_VIGIA_ATUAL']);new_thread.join(1)
        self.assertFalse(new_thread.is_alive());self.assertEqual(state['effects'],[])
    def test_new_normal_channel_return_after_ad_not_blocked_by_old_watch(self):
        env,p,state=load(self.fixed);a=state['path'];old=env['_vigia_novo'](p,a)
        state['ad']=True;self.assertFalse(env['_vigia_valido'](old))
        state['ad']=False;state['return_until']=100.;state['return_key']=a
        self.assertEqual(env['vigiar'](p,a,espera=2),'reaberto')
        self.assertEqual(state['effects'],['surface-setting','persist',('play',a)])
        self.assertFalse(env['_real_tocar_de_novo'](a,_vigia=old))
    def test_final_native_dispatch_rechecks_token_after_proxy_preparation(self):
        import sys
        env,p,state=load(self.fixed);state['path']='http://127.0.0.1:9999/a.ts';old=env['_vigia_novo'](p,state['path'])
        def connect(*a,**kw):
            env['_vigia_novo'](p,state['path']);raise OSError('closed local fixture proxy')
        with patch.dict(sys.modules,{'socket':types.SimpleNamespace(create_connection=connect)}):
            self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=old))
        self.assertEqual(state['effects'],[])
    def test_legacy_call_allowed_but_retired_watch_callback_cannot_issue_native_play(self):
        env,p,state=load(self.fixed);self.assertTrue(env['_real_tocar_de_novo'](state['path']));state['effects'].clear()
        old=env['_vigia_novo'](p,state['path']);env['_vigia_encerrar'](old)
        self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=old));self.assertEqual(state['effects'],[])

    def test_repeated_current_callback_has_exactly_one_native_open(self):
        env,p,state=load(self.fixed);token=env['_vigia_novo'](p,state['path'])
        self.assertTrue(env['_real_tocar_de_novo'](state['path'],_vigia=token))
        self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=token))
        self.assertEqual(sum(isinstance(e,tuple) and e[0]=='native' for e in state['effects']),1)
    def test_twenty_real_python_workers_old_threads_exit_after_switches(self):
        env,p,state=load(self.fixed);env['_vigia_threading']=types.SimpleNamespace(RLock=threading.RLock,Event=threading.Event);threads=[]
        for index in range(20):
            state['path']='https://fixture.invalid/channel-%d.ts'%index;state['session']+=1
            threads.append(env['iniciar'](p,state['path']))
        for thread in threads[:-1]:thread.join(1)
        self.assertTrue(all(not t.is_alive() for t in threads[:-1]))
        current=env['_VIGIA_ATUAL']
        if current is not None:env['_vigia_encerrar'](current)
        threads[-1].join(1);self.assertFalse(threads[-1].is_alive());self.assertEqual(state['effects'],[])

    def test_frozen_vast_and_ad_return_legacy_calls_match_original_even_during_ad(self):
        for initial_ad in (False,True):
            effects=[]
            for source in (self.original,self.fixed):
                env,p,state=load(source,initial_ad=initial_ad)
                self.assertTrue(env['_real_tocar_de_novo'](state['path']))
                effects.append(list(state['effects']))
            self.assertEqual(effects[0],effects[1]);self.assertEqual(len(effects[1]),1)
    def test_normal_frozen_return_not_blocked_by_cancelled_watch_token(self):
        env,p,state=load(self.fixed);old=env['_vigia_novo'](p,state['path']);state['ad']=True
        self.assertFalse(env['_real_tocar_de_novo'](state['path'],_vigia=old))
        self.assertTrue(env['_real_tocar_de_novo'](state['path']))
        self.assertEqual(sum(isinstance(e,tuple) and e[0]=='native' for e in state['effects']),1)

if __name__=='__main__':unittest.main(verbosity=2)
