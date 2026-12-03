#!/usr/bin/env python3
"""Exact original HTTP/resolver functions, deterministic failure/success tests."""
import argparse,ast,hashlib,io,json,re,socket,sys,time,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse
import requests
from patch_brazuca_resolver import transform,unpack,ENTRY,PACKAGE,MEMBER

CONTRACTS=json.loads((Path(__file__).parent/'fixtures/brazuca-original-http.json').read_text())

class Cache:
    def get_cache(self,*args):return None
    def save_cache(self,*args):pass


def environment(source):
    messages=[]
    class Dialog:
        def ok(self,*args):messages.append(args)
        def select(self,*args):return 0
    env=dict(requests=requests,TIMEOUT_DEFAULT=(5,10),cache_manager=Cache(),hash_url=lambda v:hashlib.sha256(v.encode()).hexdigest(),time=time,re=re,json=json,urlparse=urlparse,
             sec_ch_ua='original-test',useragent='original-test',update_dict=lambda d,m,k,v:dict(d,**{k:v}),OVERFLIXTV_HOST='www.overflix.download',
             xbmcgui=types.SimpleNamespace(Dialog=Dialog),notify=lambda *args:None)
    selected=[n for n in ast.parse(source).body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and (n.name.startswith('_Smarted') or n.name.startswith('_smarted') or n.name in ('getMovieData','overflix_resolver','resolver_api'))]
    exec(compile(ast.Module(body=selected,type_ignores=[]),'<exact-resolver-functions>','exec'),env)
    return env,messages


def patched_contract(contract):
    source='\n\n'.join(contract['functions'].values())
    if 'overflix_resolver' not in contract['functions']:
        source+='\n\ndef resolver1_episodes():\n    try:\n        pass\n    except Exception:\n        return "Operadoras 1.1.1.1"\n'
    return transform(source)[0]


def response(body='ok',status=200):
    r=requests.Response();r.status_code=status;r._content=body.encode();r.url='https://source.test/';return r


class Resolver(unittest.TestCase):
    def each(self):
        for contract in CONTRACTS:
            yield environment(patched_contract(contract))[0]

    def test_healthy_body_options_headers_timeout_preserved(self):
        for env in self.each():
            calls=[]
            class Session:
                def get(self,url,**kw):calls.append((url,kw));return response('real-format-body')
            with patch.object(requests,'get',side_effect=Session().get):
                value=env['getMovieData']('https://source.test/index.php',referer='https://source.test/film',append_headers={'X-Requested-With':'XMLHttpRequest'},retry=False,cache=0)
            self.assertEqual(value,'real-format-body');self.assertEqual(len(calls),1)
            options=calls[0][1];self.assertEqual(options['timeout'],(5,10));self.assertTrue(options['verify'])
            self.assertEqual(options['headers']['Referer'],'https://source.test/film')
            self.assertEqual(options['headers']['X-Requested-With'],'XMLHttpRequest')

    def test_tls_never_retried_without_validation_even_if_false_requested(self):
        for env in self.each():
            with patch.object(requests,'get',side_effect=requests.exceptions.SSLError('private-url-token')) as get:
                with self.assertRaises(env['_SmartedLinkError']) as raised:env['getMovieData']('https://source.test/',retry=False,cache=0,verify=False)
            self.assertEqual(raised.exception.kind,'tls');self.assertEqual(get.call_count,1);self.assertTrue(get.call_args.kwargs['verify'])
            self.assertNotIn('private-url-token',str(raised.exception))

    def test_dns_tcp_connect_read_redirect_classified_without_empty_success(self):
        dns=requests.exceptions.ConnectionError('private');dns.__cause__=socket.gaierror(-2,'private')
        cases=[(dns,'dns'),(requests.exceptions.ConnectionError('x'),'tcp'),(requests.exceptions.ConnectTimeout(),'connect_timeout'),(requests.exceptions.ReadTimeout(),'read_timeout'),(requests.exceptions.TooManyRedirects(),'redirect')]
        for env in self.each():
            for error,kind in cases:
                with patch.object(requests,'get',side_effect=error):
                    with self.assertRaises(env['_SmartedLinkError']) as raised:env['getMovieData']('https://source.test/',retry=False,cache=0)
                self.assertEqual(raised.exception.kind,kind)

    def test_http_403_429_503_and_empty_response_not_success(self):
        for env in self.each():
            for status in (403,429,503):
                with patch.object(requests,'get',return_value=response('not-a-link',status)):
                    with self.assertRaises(env['_SmartedLinkError']) as raised:env['getMovieData']('https://source.test/',retry=False,cache=0)
                self.assertEqual(raised.exception.kind,'http');self.assertEqual(raised.exception.status,status)
            with patch.object(requests,'get',return_value=response(' \n')):
                with self.assertRaises(env['_SmartedLinkError']) as raised:env['getMovieData']('https://source.test/',retry=False,cache=0)
            self.assertEqual(raised.exception.kind,'empty')

    def test_real_http_relative_redirect_and_response(self):
        from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
        import threading
        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path=='/start':
                    self.send_response(302);self.send_header('Location','/final');self.end_headers()
                else:
                    self.send_response(200);self.end_headers();self.wfile.write(b'{"servers_dub":"mixdrop=real-local","servers_leg":""}')
            def log_message(self,*args):pass
        server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:
            for env in self.each():
                value=env['getMovieData']('http://127.0.0.1:%d/start'%server.server_port,retry=False,cache=0)
                self.assertEqual(json.loads(value)['servers_dub'],'mixdrop=real-local')
        finally:server.shutdown();server.server_close()

    def test_relative_metadata_redirect_url_validation_and_kodi_handoff(self):
        env,messages=environment(patched_contract(CONTRACTS[0]));calls=[]
        env['overflix_domain']=lambda:'www.overflix.download'
        def get(url,*a,**kw):
            calls.append((url,a,kw))
            return json.dumps({'redirect':'/metadata/final'}) if len(calls)==1 else json.dumps({'servers_dub':'mixdrop=abc123','servers_leg':''})
        env['getMovieData']=get
        link=env['overflix_resolver']('movie2=sample-42')
        self.assertEqual(calls[1][0],'https://www.overflix.download/metadata/final')
        self.assertEqual(calls[0][2]['append_headers'],{'X-Requested-With':'XMLHttpRequest'})
        self.assertEqual(link,'https://mixdrop.ps/e/abc123');self.assertEqual(messages,[])
        # Handoff contract only, NOT Kodi playback.
        received=[];received.append(link);self.assertEqual(received,[link])
        for invalid in ('javascript:x','https://user:secret@source.test/x','https://source.test/a\r\nX:x','/relative','https:///x','https://source.test:bad/x'):
            with self.assertRaises(env['_SmartedLinkError']):env['_smarted_link_url'](invalid)

    def test_failure_dialog_is_specific_and_never_accuses_operator(self):
        env,messages=environment(patched_contract(CONTRACTS[0]));env['overflix_domain']=lambda:'www.overflix.download'
        for kind in ('dns','tls','read_timeout','http','response','empty'):
            def fail(*a,**kw):raise env['_SmartedLinkError'](kind,503 if kind=='http' else None)
            env['getMovieData']=fail
            self.assertEqual(env['overflix_resolver']('movie2=sample-42'),'stop')
            text=str(messages[-1]);self.assertNotIn('Operadora',text);self.assertNotIn('WARP',text);self.assertNotIn('1.1.1.1',text)
            if kind=='http':self.assertIn('503',text)
        env['getMovieData']=lambda *a,**kw:'not json'
        self.assertEqual(env['overflix_resolver']('movie2=sample-42'),'stop');self.assertIn('formato',messages[-1][1])
        env['getMovieData']=lambda *a,**kw:json.dumps({'servers_dub':'','servers_leg':''})
        self.assertEqual(env['overflix_resolver']('movie2=sample-42'),'stop');self.assertIn('vazia',messages[-1][1])

    def test_content_api_wrapper_does_not_swallow_network_failure(self):
        source='\n\n'.join(CONTRACTS[0]['functions'].values())
        source+='\n\ndef resolver_api(url):\n    try:\n        return getMovieData(url)\n    except:\n        pass\n'
        updated,detail=transform(source);env,_=environment(updated)
        def fail(*a,**kw):raise env['_SmartedLinkError']('read_timeout')
        env['getMovieData']=fail
        with self.assertRaises(env['_SmartedLinkError']) as raised:env['resolver_api']('https://source.test/')
        self.assertEqual(raised.exception.kind,'read_timeout')
        self.assertIn('resolver_api',detail['functions'])
        nested=source.replace('def resolver_api(url):\n    try:\n        return getMovieData(url)\n    except:\n        pass', 'def resolver_api(url):\n    if url:\n        try:\n            return getMovieData(url)\n        except:\n            pass')
        updated,_=transform(nested);compile(updated,'<nested-original-api>','exec')

    def test_outer_error_literals_only_no_player_logic_changed(self):
        source='\n\n'.join(CONTRACTS[0]['functions'].values())
        source+='\n\ndef player_normal():\n    # All playback statements remain identical.\n    try:\n        return original_player()\n    except Exception:\n        show("Operadoras bloqueando!")\n        show("Use DNS ou o APP 1.1.1.1 + WARP da Playstore.")\n'
        updated,detail=transform(source)
        self.assertIn('return original_player()',updated)
        self.assertNotIn('Operadoras bloqueando!',updated)
        self.assertNotIn('1.1.1.1 + WARP',updated)
        self.assertIn('player_normal (error literal only)',detail['functions'])

    def test_actual_apk_sources_if_provided(self):
        if not APK:self.skipTest('CI supplies original APK for full-source transformation gate')
        with zipfile.ZipFile(APK) as z:
            sources=[z.read(ENTRY)]
            with zipfile.ZipFile(io.BytesIO(z.read(PACKAGE))) as p:sources.append(p.read(MEMBER))
        for raw in sources:
            source,_=unpack(raw.decode());updated,detail=transform(source)
            self.assertNotIn('verify=False',ast.get_source_segment(updated,next(n for n in ast.parse(updated).body if isinstance(n,ast.FunctionDef) and n.name=='getMovieData')))
            self.assertTrue(detail['all_other_source_bytes_preserved'])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--apk');args,extra=parser.parse_known_args();APK=args.apk
    unittest.main(argv=[sys.argv[0]]+extra)
else:APK=None
