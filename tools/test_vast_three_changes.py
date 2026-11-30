#!/usr/bin/env python3
"""Recovered-module tests. Fixtures/local HTTP != native playback/dashboard fill."""
import argparse,ast,copy,datetime,hashlib,json,re,sys,threading,time,types,unittest,zipfile
from pathlib import Path
from collections import Counter
from patch_vast_three_changes import PATCHES,PREFIX,player_control

FIXTURE=json.loads((Path(__file__).parent/'fixtures/vast-recovered-contracts.json').read_text())
SOURCES={n:FIXTURE[n] for n in PATCHES}


def definitions(source,env,selected=None):
    nodes=ast.parse(source).body
    for n in nodes:
        if isinstance(n,ast.Assign):
            try:v=ast.literal_eval(n.value)
            except (ValueError,TypeError):continue
            for t in n.targets:
                if isinstance(t,ast.Name):env[t.id]=v
    defs=[n for n in nodes if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and (selected is None or n.name in selected)]
    exec(compile(ast.Module(body=defs,type_ignores=[]),'<recovered-modules>', 'exec'),env)
    return env


class Openings:
    def __init__(self):
        self.state={};self.calls=[];self.clock=1000
        env={'time':types.SimpleNamespace(time=lambda:self.clock),'_sem_metadados':lambda x:not x,'_ler':lambda:copy.deepcopy(self.state),
             '_gravar':self.save,'tentativa_feita':lambda key:self.state.get('tentativa')==key and 'tentativa' in self.state,
             'ja_anunciado':lambda key:self.state.get('conteudo')==key and bool(self.state.get('anunciado')),
             'ultimo_anuncio':lambda *a:self.state.get('ultimo_anuncio',0),'marcar_anunciado':lambda *a:None}
        names={'pode_anunciar','abrir_troca','marcar_conteudo','registrar_anuncio','cancelar_anuncio','reservar_tentativa'}
        definitions(PATCHES['ads_regra.py'](SOURCES['ads_regra.py']),env,names)
        self.env={'ads_regra':types.SimpleNamespace(**env),'time':types.SimpleNamespace(time=lambda:self.clock),
                  '_LOCK_OPORTUNIDADE':threading.RLock(),'intervalo_configurado':lambda:0,'vip_ativo':lambda:False,
                  '_chave_conteudo':lambda x:x,'ATIVIDADE_PREROLL':'preroll','tocar_anuncio_com_aviso':lambda *a:False}
        definitions(PATCHES['smart_ads.py'](SOURCES['smart_ads.py']),self.env,{'mostrar_preroll'})
    def save(self,value):self.state=copy.deepcopy(value);return True
    def start(self,key,session=1,fill=True):
        def dispatch(*args):self.calls.append(key);return fill
        return self.env['mostrar_preroll'](caminho=key,chave=key,sessao=session,disparar=dispatch)


def choose_fixture(xml,height=0):
    # Only local fixture fallback. Full APK tests use recovered original parser.
    import xml.etree.ElementTree as ET
    root=ET.fromstring(xml)
    for inline in root.findall('Ad/InLine'):
        media=inline.find('.//MediaFile')
        if media is not None:
            linear=inline.find('.//Linear');events={}
            for t in linear.findall('TrackingEvents/Tracking'):
                events.setdefault(t.get('event'),[]).append(t.text)
            return {'url':media.text,'id':'creative','duracao':4,'impressao':[n.text for n in inline.findall('Impression')], 'eventos':events,'errors':[n.text for n in inline.findall('Error')]}
    return None


def tracking_env():
    env={'TEMPO_MAXIMO_ANUNCIO':45,'TIMEOUT_HTTP':8,'PROFUNDIDADE_WRAPPER':5,
         'TEMPO_TELA_PRETA_AUDIO':3,'TEMPO_TRAVAMENTO_ANUNCIO':6,'time':time,'threading':threading,'re':re,'json':json,
         'xbmc':types.SimpleNamespace(Player=object,LOGWARNING=2),'sem_namespace':lambda xml:xml,
         'escolher_anuncio':choose_fixture,'tag_do_vmap':lambda xml:None}
    definitions(PATCHES['ads_vast.py'](SOURCES['ads_vast.py']),env)
    if 'tag_do_wrapper' not in env:
        def wrapper(xml):
            import xml.etree.ElementTree as ET
            node=ET.fromstring(xml).find('.//Wrapper/VASTAdTagURI')
            return node.text if node is not None else None
        env['tag_do_wrapper']=wrapper
    return env


def inline(root='https://pixels.test',impression='inline'):
    return f'''<VAST><Ad id="ad"><InLine><Impression>{root}/{impression}?[CACHEBUSTER]</Impression><Error>{root}/error?[ERRORCODE]</Error><Creatives><Creative id="creative"><Linear><Duration>00:00:04</Duration><TrackingEvents>
    <Tracking event="start">{root}/start</Tracking><Tracking event="creativeView">{root}/view</Tracking><Tracking event="firstQuartile">{root}/q1</Tracking><Tracking event="midpoint">{root}/q2</Tracking><Tracking event="thirdQuartile">{root}/q3</Tracking><Tracking event="complete">{root}/complete</Tracking><Tracking event="skip">{root}/skip</Tracking><Tracking event="progress" offset="25%">{root}/progress?[ADPLAYHEAD]</Tracking>
    </TrackingEvents><MediaFiles><MediaFile type="video/mp4" width="640" height="360">https://media.test/ad.mp4</MediaFile></MediaFiles></Linear></Creative></Creatives></InLine></Ad></VAST>'''


def wrapper_xml(target,root='https://pixels.test',impression='wrapper'):
    return f'''<VAST><Ad><Wrapper><VASTAdTagURI>{target}</VASTAdTagURI><Impression>{root}/{impression}?[CACHEBUSTER]</Impression><Error>{root}/wrapper-error?[ERRORCODE]</Error><Creatives><Creative><Linear><TrackingEvents><Tracking event="start">{root}/wrapper-start</Tracking></TrackingEvents></Linear></Creative></Creatives></Wrapper></Ad></VAST>'''


def play(env,documents,finish='ended',end_at=4,starts=True):
    state={'now':0,'observers':[]};sent=[]
    class Observer:
        def __init__(self):state['observers'].append(self)
    def sleep(seconds):
        state['now']+=seconds
        if state['now']>=end_at:
            for obs in state['observers']:
                if finish=='ended':obs.onPlayBackEnded()
                elif finish=='skip':obs.onPlayBackStopped()
                else:obs.onPlayBackError()
    env.update(xbmc=types.SimpleNamespace(Player=Observer,LOGWARNING=2),_agora=lambda:state['now'],
               _arquivo_atual=lambda:'content',_aguardar_anuncio_tocar=lambda *a,**kw:starts,
               _disparar_eventos=lambda urls:sent.extend(urls),_player_tocando_video=lambda:True,
               _garantir_tela_cheia=lambda:None,_audio_sem_quadro_video=lambda:False,
               _desligar_surface_tela_preta=lambda **kw:None,_posicao_e_duracao=lambda:(state['now'],4))
    requested=[]
    def fetch(url):requested.append(url);return documents[url]
    result=env['exibir'](tag=next(iter(documents)),baixar_tag=fetch,tocar=lambda *a:True,dormir=sleep)
    return result,sent,requested


class Tests(unittest.TestCase):
    def test_movies_episodes_channels_no_cooldown_and_no_periodic_ads(self):
        h=Openings();keys=['movie:a','episode:1x1','live:channel1','live:channel2','episode:1x2','movie:b']
        for index,key in enumerate(keys):
            self.assertTrue(h.start(key,session=index+1));h.clock+=.1
            for _ in range(3):self.assertFalse(h.start(key,session=index+20))
        self.assertEqual(h.calls,keys);self.assertLess(h.clock-1000,120)
        h.clock+=500;self.assertFalse(h.start(keys[-1],session=99))

    def test_channel_switch_same_player_session_allowed(self):
        h=Openings();self.assertTrue(h.start('live:1',session=1));self.assertTrue(h.start('live:2',session=1));self.assertEqual(h.calls,['live:1','live:2'])

    def test_nofill_one_attempt_vip_and_close_reopen(self):
        h=Openings();self.assertFalse(h.start('movie',fill=False));self.assertFalse(h.start('movie',session=2));self.assertEqual(h.calls,['movie'])
        h.state={};h.env['_ultima_sessao']=None
        self.assertTrue(h.start('movie',session=3))
        h.env['vip_ativo']=lambda:True;self.assertFalse(h.start('live:3',session=4));self.assertEqual(len(h.calls),2)

    def test_concurrent_duplicate_callbacks_single_attempt(self):
        h=Openings();workers=[threading.Thread(target=lambda:h.start('episode:1',session=1)) for _ in range(12)]
        for worker in workers:worker.start()
        for worker in workers:worker.join()
        self.assertEqual(h.calls,['episode:1'])

    def test_wrapper_inline_impression_once_and_new_opening_counts_again(self):
        env=tracking_env();docs={'https://vast.test/root':wrapper_xml('https://vast.test/child'), 'https://vast.test/child':inline()}
        for _ in range(2):
            result,sent,requested=play(env,docs)
            self.assertTrue(result['exibido']);self.assertEqual(requested,list(docs))
            paths=[x.split('?')[0] for x in sent]
            self.assertEqual(paths.count('https://pixels.test/inline'),1);self.assertEqual(paths.count('https://pixels.test/wrapper'),1)
            for event in ('start','wrapper-start','complete','q1','q2','q3','view'):self.assertEqual(paths.count('https://pixels.test/'+event),1)

    def test_duplicate_wrapper_inline_pixels_dedup_before_macros(self):
        env=tracking_env();docs={'https://vast.test/root':wrapper_xml('https://vast.test/child',impression='shared'),'https://vast.test/child':inline(impression='shared')}
        _,sent,_=play(env,docs)
        self.assertEqual(sum(x.startswith('https://pixels.test/shared?') for x in sent),1)
        annonce={'url':'https://media.test/ad.mp4'};out=[];env['_disparar_eventos']=lambda urls:out.extend(urls)
        workers=[threading.Thread(target=lambda:env['_vast_tracking_send'](annonce,'impression',['https://pixels.test/same?[CACHEBUSTER]'])) for _ in range(10)]
        for w in workers:w.start()
        for w in workers:w.join()
        self.assertEqual(len(out),1)

    def test_no_start_no_impression_and_no_fill_no_tracking(self):
        env=tracking_env();result,sent,_=play(env,{'https://vast.test/root':inline()},starts=False)
        self.assertFalse(result['exibido']);self.assertFalse(any('/inline?' in x or x.endswith('/start') for x in sent))
        result,sent,_=play(env,{'https://vast.test/root':'<VAST/>'});self.assertFalse(result['exibido']);self.assertEqual(sent,[])

    def test_early_end_does_not_invent_quartiles_skip_not_complete(self):
        for finish,at in (('ended',.2),('skip',1.2),('error',.2)):
            env=tracking_env();_,sent,_=play(env,{'https://vast.test/root':inline()},finish=finish,end_at=at)
            paths=[x.split('?')[0] for x in sent]
            if finish=='ended':self.assertNotIn('https://pixels.test/q1',paths);self.assertIn('https://pixels.test/complete',paths)
            else:self.assertNotIn('https://pixels.test/complete',paths)
            if finish=='skip':self.assertIn('https://pixels.test/skip',paths)

    def test_real_local_http_tracking_once_not_provider_accounting(self):
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        received=[]
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                received.append(self.path);self.send_response(200);self.end_headers();self.wfile.write(b'ok')
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            env=tracking_env();root='http://127.0.0.1:%d'%server.server_port
            ad=env['_vast_tracking_metadata']({'url':'https://media.test/ad.mp4'},[(root+'/vast',inline(root,impression='same'))])
            env['_disparar_eventos']=lambda urls:env['disparar'](urls)
            for _ in range(3):env['_vast_tracking_send'](ad,'impression',ad['impressao'])
            self.assertEqual(len(received),1);self.assertNotIn('[CACHEBUSTER]',received[0])
        finally:server.shutdown();server.server_close()

    def test_recovered_native_monitor_hooks_cover_movie_episode_and_live(self):
        h=Openings();current={'file':'','playing':True};calls=[]
        class Player:
            def getPlayingFile(self):return current['file']
            def isPlayingVideo(self):return current['playing']
        h.env.update(_BasePlayer=object,threading=threading,
                     time=types.SimpleNamespace(time=lambda:h.clock,monotonic=lambda:h.clock),
                     xbmc=types.SimpleNamespace(Player=Player,getInfoLabel=lambda x:'',getCondVisibility=lambda x:True,executebuiltin=lambda x:None,LOGWARNING=2),
                     _e_video=lambda player:current['playing'],_normalizar_caminho_chave=lambda x:x,
                     usar_vast=lambda:True,android=lambda:False,
                     abrir_anuncio=lambda *args:calls.append(current['file']) or False,
                     esquecer=lambda:h.state.clear())
        # Use the actual unchanged native callback class from the base.
        definitions(PATCHES['smart_ads.py'](SOURCES['smart_ads.py']),h.env,{'MonitorPreRoll'})
        monitor=h.env['MonitorPreRoll']()
        for path in ('movie:a','series:1x1','live:one','live:two'):
            current['file']=path;monitor.onPlayBackStarted();monitor.onAVStarted();monitor.onPlay()
        self.assertEqual(calls,['movie:a','series:1x1','live:one','live:two'])
        # A channel switch can keep Kodi's same playback session.
        current['file']='live:three';monitor.onAVStarted();self.assertEqual(calls[-1],'live:three')
        self.assertEqual(len(calls),5)

    def test_tracking_context_macros_and_relative_pixel_urls(self):
        env=tracking_env();ad=env['_vast_tracking_metadata']({'url':'https://media.test/a b.mp4','eventos':{}},[('https://vast.test/root',inline())])
        url=env['_vast_tracking_expand']('https://pixels.test/x?p=[ADPLAYHEAD]&a=[ASSETURI]&e=[ERRORCODE]',ad,1.25,405)
        self.assertIn('00%3A00%3A01.250',url);self.assertIn('https%3A%2F%2Fmedia.test%2Fa%20b.mp4',url);self.assertIn('e=405',url)
        doc=inline().replace('https://pixels.test/inline','/pixel')
        ad=env['_vast_tracking_metadata']({'url':'https://media.test/ad.mp4'},[('https://vast.test/root',doc)])
        self.assertIn('https://vast.test/pixel?[CACHEBUSTER]',ad['impressao'])

    def test_every_untouched_function_constant_player_and_monitor_identical(self):
        for name,fn in PATCHES.items():fn(SOURCES[name])
        self.assertEqual(player_control(SOURCES['ads_vast.py']),player_control(PATCHES['ads_vast.py'](SOURCES['ads_vast.py'])))
        old=ast.parse(SOURCES['smart_ads.py']);new=ast.parse(PATCHES['smart_ads.py'](SOURCES['smart_ads.py']))
        classes=lambda tree:[ast.dump(n) for n in tree.body if isinstance(n,ast.ClassDef)]
        self.assertEqual(classes(old),classes(new))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--apk');args,extra=p.parse_known_args()
    if args.apk:
        with zipfile.ZipFile(args.apk) as archive:SOURCES={n:archive.read(PREFIX+n).decode() for n in PATCHES}
    unittest.main(argv=[sys.argv[0]]+extra)
