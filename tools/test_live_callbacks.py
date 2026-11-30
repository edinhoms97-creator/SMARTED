#!/usr/bin/env python3
"""Queue/ownership and paired VOD regression tests; NOT native playback proof."""
import argparse,ast,importlib.util,json,sys,threading,types,unittest,zipfile
from pathlib import Path
from patch_live_callbacks import transform,verify_vod_ast,ENTRY

ROOT=Path(__file__).resolve().parents[1]
contract=json.loads((ROOT/'docs/evidence/native-complete/source-contract.json').read_text())
SOURCE='\n\n'.join(n['source'] for n in contract['modules']['ads_vast.py']['selected'].values())


def _scenario(mode='complete',stale=False,strip_query=False):
    ad_url='https://media.test/ad.mp4?session=active'
    runtime_url=ad_url.split('?',1)[0] if strip_query else ad_url
    state={'now':0.,'path':'channel/live.m3u8','playing':True,'position':87.,'players':[],'events':[],'bound':False,'done':False}
    class Player:
        def __init__(self):self.creator=threading.get_ident();state['players'].append(self)
        def getPlayingFile(self):return state['path']
        def isPlayingVideo(self):return state['playing']
        def getTime(self):return state['position']
    def callback(name):
        for p in list(state['players']):
            if p.creator==threading.get_ident() and hasattr(p,name):getattr(p,name)()
    def sleep(ms):
        state['now']+=ms/1000.
        if not state['bound'] and state['now']>=.3:
            state.update(bound=True,path=runtime_url,position=0.,playing=True)
            callback('onAVStarted')
        elif state['bound'] and not state['done']:
            state['position']+=ms/1000.
        if stale and 2<state['now']<2.15:callback('onPlayBackEnded')
        if state['bound'] and mode=='complete' and state['position']>=24 and not state['done']:
            state.update(done=True,playing=False,path='');callback('onPlayBackEnded');callback('onPlayBackEnded')
        if state['bound'] and mode in ('stop','error','replace','replace-end') and state['position']>=8 and not state['done']:
            state['done']=True
            if mode in ('replace','replace-end'):
                state.update(path='user/another.mp4',playing=True);callback('onAVStarted')
                if mode=='replace-end':
                    state.update(path='',playing=False);callback('onPlayBackEnded')
            else:
                state.update(playing=False,path='');callback('onPlayBackStopped' if mode=='stop' else 'onPlayBackError')
        if state['bound'] and mode=='eof-only' and state['position']>=18 and not state['done']:state.update(done=True,playing=False,path='')
    xbmc=types.SimpleNamespace(Player=Player,sleep=sleep)
    old=sys.modules.get('xbmc');sys.modules['xbmc']=xbmc
    try:
        spec=importlib.util.spec_from_file_location('vast_live_test',ROOT/'android-build/live-callback/vast_live.py')
        live=importlib.util.module_from_spec(spec);spec.loader.exec_module(live)
    finally:
        if old is None:sys.modules.pop('xbmc',None)
        else:sys.modules['xbmc']=old
    tracks=[]
    def send(ad,event,urls,**kw):tracks.append(event);state['events'].append(event)
    def restore(saved,**kw):
        state['events'].append('restore');state.update(path=saved['caminho'],playing=True);return True
    vast=types.SimpleNamespace(_agora=lambda:state['now'],_tocar=lambda *a:True,ESPERA_INICIO=10,
        TEMPO_TRAVAMENTO_ANUNCIO=6.,TEMPO_TELA_PRETA_AUDIO=2.5,_vast_tracking_send=send,
        _vast_tracking_progress=lambda *a:None,_garantir_tela_cheia=lambda:None,
        _audio_sem_quadro_video=lambda:False,_posicao_e_duracao=lambda:(state['position'],24.),
        _desligar_surface_tela_preta=lambda **kw:None,restaurar=restore,
        _player_tocando_video=lambda:state['playing'],_candidatos_restauracao=lambda s:[s['caminho']])
    ad={'url':ad_url,'duracao':24.,'eventos':{e:['https://pixel.test/'+e] for e in ('start','firstQuartile','midpoint','thirdQuartile','complete','skip')}}
    def exibir(**kwargs):return kwargs['_reproduzir_live'](ad,log=kwargs.get('log'),tempo_maximo=kwargs['tempo_maximo'])
    vast.exibir=exibir
    receipt=live.exibir_e_devolver_live(vast,{'ao_vivo':True,'caminho':'channel/live.m3u8'},tempo_maximo=45)
    return receipt,state,tracks,live


def scenario(*args, **kwargs):
    result=[]
    errors=[]
    def worker():
        try:result.append(_scenario(*args, **kwargs))
        except BaseException as error:errors.append(error)
    thread=threading.Thread(target=worker,name='smarted-vast-preroll')
    thread.start();thread.join(3)
    if thread.is_alive():raise AssertionError('blocked worker')
    if errors:raise errors[0]
    return result[0]


class Tests(unittest.TestCase):
    def test_three_live_cycles_complete_once_only_after_real_modeled_native_callback(self):
        for _ in range(3):
            receipt,state,tracks,_=scenario()
            self.assertEqual(receipt['motivo'],'concluido');self.assertEqual(tracks.count('complete'),1)
            self.assertEqual(state['events'].count('restore'),1)
            self.assertLess(state['events'].index('complete'),state['events'].index('restore'))
            self.assertGreaterEqual(state['now'],24);self.assertTrue(receipt['retomada_confirmada'])
    def test_native_kodi_query_omission_three_live_cycles(self):
        for _ in range(3):
            receipt,state,tracks,live=scenario(strip_query=True)
            self.assertEqual(receipt['motivo'],'concluido')
            self.assertEqual(tracks.count('complete'),1)
            self.assertEqual(state['events'].count('restore'),1)
            self.assertTrue(receipt['retomada_confirmada'])
        self.assertFalse(live._matches('https://media.test/ad.mp4?session=foreign','https://media.test/ad.mp4?session=active'))
        self.assertFalse(live._matches('https://other.test/ad.mp4','https://media.test/ad.mp4?session=active'))
        self.assertFalse(live._matches('https://media.test/another.mp4','https://media.test/ad.mp4?session=active'))

    def test_stale_end_while_ad_is_playing_does_not_complete(self):
        receipt,state,tracks,_=scenario(stale=True)
        self.assertEqual(receipt['motivo'],'concluido');self.assertGreaterEqual(state['now'],24)
        self.assertEqual(tracks.count('complete'),1)
    def test_eof_and_75_percent_without_callback_cannot_complete(self):
        receipt,state,tracks,_=scenario('eof-only')
        self.assertEqual(receipt['motivo'],'falha-callback');self.assertNotIn('complete',tracks)
        self.assertEqual(state['events'].count('restore'),1);self.assertLess(state['now'],45.5)
    def test_existing_timeout_and_real_errors_recover_once_without_complete(self):
        for mode,reason in [('timeout','timeout-anuncio'),('stop','pulado'),('error','erro-player')]:
            receipt,state,tracks,_=scenario(mode)
            self.assertEqual(receipt['motivo'],reason);self.assertNotIn('complete',tracks)
            self.assertEqual(state['events'].count('restore'),1);self.assertLess(state['now'],46)
    def test_unrelated_user_stream_not_overwritten(self):
        for mode in ('replace','replace-end'):
            receipt,state,tracks,_=scenario(mode)
            self.assertEqual(receipt['motivo'],'conteudo-substituido');self.assertNotIn('restore',state['events'])
            self.assertNotIn('complete',tracks)
    def test_scope_ast_preserves_every_original_function_after_removing_only_live_dispatch(self):
        verify_vod_ast(ast.parse(SOURCE),ast.parse(transform(SOURCE)))
        before={n.name:ast.dump(n) for n in ast.parse(SOURCE).body if isinstance(n,ast.FunctionDef)}
        after={n.name:ast.dump(n) for n in ast.parse(transform(SOURCE)).body if isinstance(n,ast.FunctionDef)}
        for name in before:
            if name not in ('exibir','exibir_e_devolver'):self.assertEqual(before[name],after[name],name)
    def test_vod_before_and_after_use_same_call_arguments_and_receipt_for_all_outcomes(self):
        for reason in ('concluido','interrompido','erro-player','timeout-anuncio','nao-iniciou'):
            runs=[]
            for source in (SOURCE,transform(SOURCE)):
                calls=[];receipt={'exibido':reason!='nao-iniciou','motivo':reason,'precisa_restaurar':True,'url_anuncio':'ad'}
                env={'TEMPO_MAXIMO_ANUNCIO':45,'xbmc':types.SimpleNamespace(getCondVisibility=lambda q:False),
                     'exibir':lambda **kw:(calls.append(('exibir',kw)) or dict(receipt)),
                     'restaurar':lambda *a,**kw:(calls.append(('restaurar',a,kw)) or True),
                     '_player_tocando_video':lambda:True}
                node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver')
                exec(compile(ast.Module(body=[node],type_ignores=[]),'<paired-vod>','exec'),env)
                result=env['exibir_e_devolver'](estado={'caminho':'movie.mp4','ao_vivo':False},tag='unchanged-tag')
                runs.append((calls,result))
            self.assertEqual(runs[0],runs[1])
    def test_duplicate_live_invocation_rejected_without_wait(self):
        _,_,_,live=scenario()
        receipt=live.exibir_e_devolver_live(None,{'ao_vivo':True})
        self.assertEqual(receipt['motivo'],'live-requer-worker')
        result=[]
        with live._SESSION_LOCK:
            thread=threading.Thread(target=lambda:result.append(live.exibir_e_devolver_live(None,{'ao_vivo':True})))
            thread.start();thread.join(1)
        self.assertEqual(result[0]['motivo'],'live-ocupado')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apk');a,extra=p.parse_known_args()
    if a.apk:
        with zipfile.ZipFile(a.apk) as z:SOURCE=z.read(ENTRY).decode()
    unittest.main(argv=[sys.argv[0]]+extra)
