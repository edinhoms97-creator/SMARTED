#!/usr/bin/env python3
"""CONTROLLED restoration tests; not playback or provider proof."""
import ast,os,sys,threading,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from patch_vast_restore_stability import PATCHES,assert_scope,smart,vod_gate
from test_vast_three_changes import definitions
ROOT=Path(__file__).resolve().parents[1]
def sources():
    if os.environ.get('RESTORE_TEST_APK'):
        with zipfile.ZipFile(os.environ['RESTORE_TEST_APK']) as z:return {n:z.read('assets/addons/service.smarted.bootstrap/'+n).decode() for n in PATCHES}
    from patch_live_callbacks import transform
    return {'smart_ads.py':(ROOT/'.cache/live-vod-smart_ads.py').read_text(),'ads_vast.py':transform((ROOT/'.cache/live-vod-ads_vast.py').read_text()),'vast_live.py':(ROOT/'android-build/live-callback/vast_live.py').read_text()}
S=sources()
def monitor(source):
    env={'_BasePlayer':object,'threading':threading,'usar_vast':lambda:True,'android':lambda:True}
    definitions(source,env,{'MonitorPreRoll'});m=env['MonitorPreRoll']();m._caminho=lambda:'vod';return m,env
class Tests(unittest.TestCase):
    def test_exact_scope_no_lifecycle_module_or_new_observer_tracking_rules(self):
        for name,transform in PATCHES.items():
            after=transform(S[name]);assert_scope(S[name],after,name)
            self.assertNotIn('vast_lifecycle',after);self.assertNotIn('live_reopen',after)
        def functions(src):return {n.name:ast.dump(n) for n in ast.walk(ast.parse(src)) if isinstance(n,ast.FunctionDef)}
        before=functions(S['ads_vast.py']);after=functions(vod_gate(S['ads_vast.py']))
        for n in before:
            if n!='exibir_e_devolver':self.assertEqual(before[n],after[n],n)
        before=functions(S['smart_ads.py']);after=functions(smart(S['smart_ads.py']))
        for n in ('mostrar_preroll','onAVStarted','onPlayBackStarted','onPlay','onPlayBackStopped','onPlayBackEnded','iniciar_monitor'):
            self.assertEqual(before[n],after[n],n)
    def test_original_thread_start_failure_reproduced_then_cleaned(self):
        old,_=monitor(S['smart_ads.py']);new,_=monitor(smart(S['smart_ads.py']))
        with patch.object(threading.Thread,'start',side_effect=RuntimeError('thread unavailable')):
            with self.assertRaises(RuntimeError):old._disparar('preroll',None)
            self.assertTrue(old._em_vast)
            for _ in range(5):self.assertFalse(new._disparar('preroll',None));self.assertFalse(new._em_vast)
    def test_existing_worker_exception_cancels_and_releases_original_lock(self):
        m,env=monitor(smart(S['smart_ads.py']));cancel=[]
        env.update(abrir_anuncio=lambda *a:(_ for _ in ()).throw(ValueError('injected controlled failure')),ads_regra=types.SimpleNamespace(cancelar_anuncio=lambda:cancel.append(True)))
        for _ in range(5):
            with self.assertRaises(ValueError):m._ciclo_vast('preroll',None,'vod')
            self.assertFalse(m._em_vast);self.assertFalse(m._vast_lock.locked())
        self.assertEqual(len(cancel),5)
    def gate(self,mode='no-fill',live=False,initial_paused=False):
        state={'paused':initial_paused,'path':'content','events':[]}
        class Player:
            def pause(self):state['paused']=not state['paused'];state['events'].append('pause-toggle')
        env={'TEMPO_MAXIMO_ANUNCIO':45,'xbmc':types.SimpleNamespace(Player=Player,getCondVisibility=lambda *a:state['paused']),
             'estado_do_conteudo':lambda **kw:{'caminho':'content','ao_vivo':live},'_player_tocando_video':lambda:True,'_arquivo_atual':lambda:state['path']}
        def exhibit(**kw):
            state['events'].append('request');self.assertEqual(state['paused'],False if live else True)
            if mode=='exception':raise OSError('injected existing request failure')
            if mode=='changed':state.update(path='user-new-content',paused=False)
            return {'exibido':mode=='complete','motivo':'concluido' if mode=='complete' else 'vast-sem-criativo'}
        def restore(*a,**kw):state['events'].append('original-restore');state['paused']=initial_paused;return True
        env.update(exibir=exhibit,restaurar=restore)
        if live:
            # Original live dispatch is outside VOD gate; test only VOD wrapper
            # source with that unchanged branch removed for isolated execution.
            text=vod_gate(S['ads_vast.py']);node=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver')
            node.body=[n for n in node.body if not(isinstance(n,ast.If) and ast.unparse(n.test)=="estado and estado.get('ao_vivo')")]
            exec(compile(ast.Module(body=[node],type_ignores=[]),'<controlled-wrapper>','exec'),env)
        else:definitions(vod_gate(S['ads_vast.py']),env,{'exibir_e_devolver'})
        if mode=='exception':
            with self.assertRaises(OSError):env['exibir_e_devolver']()
        else:env['exibir_e_devolver']()
        return state
    def test_vod_held_until_resolved_then_same_original_no_fill_policy(self):
        s=self.gate();self.assertFalse(s['paused']);self.assertEqual(s['events'],['pause-toggle','request','pause-toggle'])
    def test_original_success_recovery_used_no_new_content_open(self):
        s=self.gate('complete');self.assertFalse(s['paused']);self.assertEqual(s['events'],['pause-toggle','request','original-restore'])
    def test_exception_cleans_only_own_pause(self):self.assertFalse(self.gate('exception')['paused'])
    def test_user_new_stream_and_initial_pause_preserved(self):
        s=self.gate('changed');self.assertEqual(s['path'],'user-new-content');self.assertEqual(s['events'],['pause-toggle','request'])
        self.assertTrue(self.gate(initial_paused=True)['paused'])
    def test_live_does_not_use_vod_pause(self):self.assertEqual(self.gate(live=True)['events'],['request'])
if __name__=='__main__':unittest.main()
