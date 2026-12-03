#!/usr/bin/env python3
"""Live-only interruption reproduction; exact VAST lifecycle kept intact.

Controlled player/clock/frames and real mutex races, NOT physical playback.
"""
import argparse,ast,copy,json,os,sys,threading,time,types,unittest,zipfile
from pathlib import Path
from patch_live_vast_completion import transform,ENTRY
from test_vast_three_changes import tracking_env,definitions,inline

FIXTURE=json.loads((Path(__file__).parent/'fixtures/live-vast-current-contracts.json').read_text())
SOURCE=FIXTURE['ao_vivo.py']
VAST=None
PREFIX='assets/addons/service.smarted.bootstrap/'


def watchdog(source,state,player):
    env={'os':os,'time':types.SimpleNamespace(time=lambda:state['now'],sleep=lambda dt:state.__setitem__('now',state['now']+dt)),
         'xbmc':types.SimpleNamespace(getCondVisibility=lambda x:False,LOGWARNING=2),'xbmcvfs':types.SimpleNamespace()}
    definitions(source,env)
    def reopen(path):
        state['events'].append(('watchdog-reopen',round(state['now'],3)))
        state['path']=path
        for observer in state.get('observers',[]):observer.onPlayBackStopped()
        return True
    env.update(tem_imagem=lambda:state.get('image',False),tem_audio=lambda:True,fallback_ligado=lambda:False,
               aplicar_fallback=lambda *a:state['events'].append(('surface-fallback',round(state['now'],3))),
               marcar_fallback=lambda *a:None,_tocar_de_novo=reopen)
    return env


def lifecycle(source,live=True,mode='complete'):
    state={'now':0,'path':'channel/live.m3u8' if live else 'movie.mp4','events':[],'observers':[],'image':False,'watch_once':False}
    class Player:
        _em_vast=True
        _vast_lock=threading.Lock()
        def getPlayingFile(self):return state['path']
        def isPlayingVideo(self):return True
    player=Player();watch=watchdog(source,state,player)
    env=tracking_env()
    if VAST:
        # Load unchanged actual current VAST definitions from the original APK.
        env=definitions(VAST,env)
    else:
        definitions(FIXTURE['exibir_e_devolver'],env)
    class Observer:
        def __init__(self):state['observers'].append(self)
    duration=4 if mode!='timeout' else 90
    ad_url='https://media.test/ad.mp4'
    def sleep(dt):
        state['now']+=dt
        if live and not state['watch_once']:
            state['watch_once']=True
            state['events'].append(('watchdog-start',round(state['now'],3)))
            watch['vigiar'](player,'channel/live.m3u8',espera=2)
        for observer in state['observers']:
            if mode=='error' and state['now']>=.8:observer.onPlayBackError()
            if mode=='complete' and state['now']>=duration:observer.onPlayBackEnded()
    def touch(url,*args):state['path']=url;state['events'].append(('ad-start',state['now']));return True
    def send(urls):
        for url in urls:state['events'].append(('pixel:'+url.split('?')[0].rsplit('/',1)[-1],round(state['now'],3)))
    def restore(saved,**kwargs):
        state['events'].append(('restore-live' if saved['ao_vivo'] else 'restore-vod',round(state['now'],3)))
        state['path']=saved['caminho'];return True
    env.update(xbmc=types.SimpleNamespace(Player=Observer,getCondVisibility=lambda x:False,LOGWARNING=2),
               _agora=lambda:state['now'],_arquivo_atual=lambda:state['path'],_aguardar_anuncio_tocar=lambda *a,**kw:mode!='not-started',
               _disparar_eventos=send,_player_tocando_video=lambda:True,_garantir_tela_cheia=lambda:None,
               _audio_sem_quadro_video=lambda:False,_desligar_surface_tela_preta=lambda **kw:None,
               _posicao_e_duracao=lambda:(state['now'],duration),restaurar=restore)
    saved={'ao_vivo':live,'caminho':'channel/live.m3u8' if live else 'movie.mp4','posicao':73.5}
    # Existing monitor owns its mutex throughout VAST and original restoration.
    with player._vast_lock:
        receipt=env['exibir_e_devolver'](tag='https://vast.test/root',baixar_tag=lambda url:inline(),tocar=touch,dormir=sleep,estado=saved,tempo_maximo=6)
    player._em_vast=False
    return receipt,state,watch,player


class Tests(unittest.TestCase):
    def test_original_reproduces_channel_interrupt_before_complete(self):
        receipt,state,_,_=lifecycle(SOURCE)
        names=[e[0] for e in state['events']]
        self.assertIn('watchdog-reopen',names)
        self.assertNotIn('pixel:complete',names)
        self.assertLess(state['now'],4)
        self.assertNotEqual(receipt['motivo'],'concluido')

    def test_live_reaches_simulated_ended_and_complete_before_single_restore(self):
        receipt,state,_,_=lifecycle(transform(SOURCE))
        names=[e[0] for e in state['events']]
        self.assertEqual(receipt['motivo'],'concluido');self.assertIn('pixel:complete',names)
        self.assertNotIn('watchdog-reopen',names);self.assertNotIn('surface-fallback',names)
        self.assertLess(names.index('pixel:complete'),names.index('restore-live'))
        self.assertEqual(names.count('restore-live'),1);self.assertGreaterEqual(state['now'],4)

    def test_vod_receipts_and_tracking_exactly_equal_before_after(self):
        for mode in ('complete','error','timeout','not-started'):
            before,old,_,_=lifecycle(SOURCE,live=False,mode=mode)
            after,new,_,_=lifecycle(transform(SOURCE),live=False,mode=mode)
            self.assertEqual(before,after);self.assertEqual(old['events'],new['events'])
            self.assertEqual(old['now'],new['now']);self.assertEqual(old['path'],new['path'])

    def test_error_timeout_and_not_started_restore_live_without_complete(self):
        for mode in ('error','timeout','not-started'):
            receipt,state,_,_=lifecycle(transform(SOURCE),mode=mode)
            names=[e[0] for e in state['events']]
            self.assertNotIn('pixel:complete',names);self.assertEqual(names.count('restore-live'),1)
            self.assertNotIn('watchdog-reopen',names);self.assertLessEqual(state['now'],6.2)

    def test_active_guard_and_held_mutex_do_not_wait_or_change_live_settings(self):
        state={'now':0,'path':'channel/live.m3u8','events':[]}
        player=types.SimpleNamespace(_em_vast=True,_vast_lock=threading.Lock(),isPlayingVideo=lambda:True)
        env=watchdog(transform(SOURCE),state,player)
        self.assertEqual(env['vigiar'](player,'channel/live.m3u8',espera=2),'ignorado');self.assertEqual(state['now'],0)
        player._em_vast=False
        with player._vast_lock:
            started=time.monotonic();self.assertEqual(env['vigiar'](player,'channel/live.m3u8',espera=2),'ignorado')
            self.assertLess(time.monotonic()-started,.5)
        self.assertEqual(state['events'],[])

    def test_vast_start_after_deadline_is_caught_before_fallback(self):
        for source,expected in ((SOURCE,'reaberto'),(transform(SOURCE),'ignorado')):
            state={'now':0,'path':'channel/live.m3u8','events':[]}
            player=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock(),isPlayingVideo=lambda:True)
            env=watchdog(source,state,player)
            def sleep(dt):
                state['now']+=dt
                if state['now']>=2:player._em_vast=True
            env['time'].sleep=sleep
            self.assertEqual(env['vigiar'](player,'channel/live.m3u8',espera=2),expected)

    def test_existing_lock_serializes_last_instant_ad_start_without_deadlock(self):
        state={'now':0,'path':'channel/live.m3u8','events':[]};workers=[];entered=threading.Event()
        player=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock(),isPlayingVideo=lambda:True)
        env=watchdog(transform(SOURCE),state,player)
        def fallback(*args):
            player._em_vast=True
            def cycle():
                with player._vast_lock:state['events'].append(('ad-start',state['now']));entered.set()
            worker=threading.Thread(target=cycle);workers.append(worker);worker.start()
            self.assertFalse(entered.is_set())
        env['aplicar_fallback']=fallback
        self.assertEqual(env['vigiar'](player,'channel/live.m3u8',espera=2),'reaberto')
        for w in workers:w.join(timeout=2);self.assertFalse(w.is_alive())
        names=[x[0] for x in state['events']]
        self.assertLess(names.index('watchdog-reopen'),names.index('ad-start'))
        self.assertTrue(player._vast_lock.acquire(False));player._vast_lock.release()

    def test_normal_channel_recovery_after_ad_and_plain_player_unchanged(self):
        for with_monitor_fields in (False,True):
            results=[]
            for source in (SOURCE,transform(SOURCE)):
                state={'now':0,'path':'channel/live.m3u8','events':[]}
                player=types.SimpleNamespace(isPlayingVideo=lambda:True)
                if with_monitor_fields:player._em_vast=False;player._vast_lock=threading.Lock()
                env=watchdog(source,state,player)
                results.append((env['vigiar'](player,'channel/live.m3u8',espera=2),state))
            self.assertEqual(results[0],results[1]);self.assertEqual(results[1][0],'reaberto')

    def test_original_image_ok_and_original_timeout_values_preserved(self):
        for source in (SOURCE,transform(SOURCE)):
            state={'now':0,'path':'channel/live.m3u8','events':[],'image':True}
            player=types.SimpleNamespace(_em_vast=False,isPlayingVideo=lambda:True)
            env=watchdog(source,state,player)
            self.assertEqual(env['vigiar'](player,'channel/live.m3u8'),'ok');self.assertEqual(state['now'],0)
            self.assertEqual(env['ESPERA_PADRAO'],12);self.assertEqual(env['PASSO'],.5)
            self.assertEqual(env['vigiar'](player,'movie.mp4'),'ignorado')

    def test_lock_released_on_original_fallback_exception(self):
        state={'now':0,'path':'channel/live.m3u8','events':[]}
        player=types.SimpleNamespace(_em_vast=False,_vast_lock=threading.Lock(),isPlayingVideo=lambda:True)
        env=watchdog(transform(SOURCE),state,player)
        def fail(*args):raise RuntimeError('original recovery failure')
        env['aplicar_fallback']=fail
        with self.assertRaises(RuntimeError):env['vigiar'](player,'channel/live.m3u8',espera=2)
        self.assertTrue(player._vast_lock.acquire(False));player._vast_lock.release()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apk');p.add_argument('--report',type=Path);args,extra=p.parse_known_args()
    if args.apk:
        with zipfile.ZipFile(args.apk) as a:SOURCE=a.read(ENTRY).decode();VAST=a.read(PREFIX+'ads_vast.py').decode()
    result=unittest.main(argv=[sys.argv[0]]+extra,exit=False).result
    if not result.wasSuccessful():sys.exit(1)
    if args.report:
        before,old,_,_=lifecycle(SOURCE)
        after,new,_,_=lifecycle(transform(SOURCE))
        report={'kind':'controlled-clock-player-frames-and-callbacks; NOT physical playback',
                'tests_run':result.testsRun,'passed':True,'source':'exact APK modules' if args.apk else 'redacted local fixture',
                'before':{'receipt':before,'events':old['events']},'after':{'receipt':after,'events':new['events']},
                'vod_paired_regressions':['complete','error','timeout','not-started'],
                'real_ad_or_channel_playback':False,'tracking_pixels_to_provider_sent':False}
        args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,indent=2)+'\n')
        print('::notice title=Live VAST controlled regression::'+json.dumps(report))
