#!/usr/bin/env python3
"""Exercise the patch against a synthetic addon or the real pinned APK in CI."""
import ast
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch
import zipfile

from patch_original_ads import patch_routing, patch_vast, TAG

ROOT = Path(__file__).resolve().parent.parent


def sources():
    path = os.environ.get('ORIGINAL_APK')
    if path:
        with zipfile.ZipFile(path) as archive:
            prefix = 'assets/addons/service.smarted.bootstrap/'
            return (archive.read(prefix + 'ads_vast.py').decode('utf-8-sig'),
                    archive.read(prefix + 'smart_ads.py').decode('utf-8-sig'))
    return ('''import time
import xbmc
TEMPO_MAXIMO_ANUNCIO = 45
PROFUNDIDADE_WRAPPER = 5
QUARTIS = [("firstQuartile", .25), ("midpoint", .5), ("thirdQuartile", .75)]
def tag_configurada(padrao=''): pass
def disparar(urls): pass
def reproduzir(anuncio, log=None, tempo_maximo=45, tocar=None, dormir=None, anterior=''): pass
def exibir(log=None, tag='', altura_tela=0, tempo_maximo=45, baixar_tag=None, tocar=None, dormir=None): pass
def _candidatos_restauracao(estado):
    saida = estado['caminhos']
    return saida
def escolher_anuncio(dados, altura):
    import xml.etree.ElementTree as ET
    root = ET.fromstring(dados)
    inline = root.find('.//InLine')
    if inline is None: return None
    return {'url': inline.find('.//MediaFile').text, 'duracao': 30,
            'impressao': [x.text for x in inline.findall('Impression')], 'eventos': {}}
def sem_namespace(xml): return xml
def tag_do_wrapper(xml):
    import xml.etree.ElementTree as ET
    el = ET.fromstring(xml).find('.//VASTAdTagURI')
    return el.text if el is not None else ''
def tag_do_vmap(xml): return ''
''', '''PERFIL_CELULAR = 'mobile'
MOTOR_VAST = 'vast'
MOTOR_ADMOB = 'admob'
def perfil_dispositivo(): return ('mobile', '')
def motor_anuncio(agora=None):
    """original"""
    return MOTOR_ADMOB, 'original'
def tocar_anuncio(atividade, log=None, uri=''):
    return 'legacy-admob'
''')


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        original, routing = sources()
        cls.modified = patch_vast(original)
        cls.routing = patch_routing(routing)
        cls.original = original
        cls.original_routing = routing

    def module(self):
        module = types.ModuleType('smarted_original_test')
        module.__file__ = '/tmp/ads_vast.py'
        with patch.dict(sys.modules, {'xbmc': types.SimpleNamespace()}):
            exec(compile(self.modified, module.__file__, 'exec'), module.__dict__)
        return module

    def test_unchanged_functions_preserved_and_metadata(self):
        before, after = ast.parse(self.original), ast.parse(self.modified)
        get = lambda tree, name: next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        for name in ('escolher_anuncio', 'exibir_e_devolver'):
            try:
                self.assertEqual(ast.dump(get(before, name)), ast.dump(get(after, name)))
            except StopIteration:
                pass  # synthetic stub does not define exibir_e_devolver
        self.assertIn('474056', self.modified)
        self.assertIn('SMARTED', self.modified)
        self.assertEqual(self.module().tag_configurada('https://wrong.invalid/'), TAG)

    def test_all_device_profiles_route_exclusively_to_vast(self):
        tree = ast.parse(self.routing)
        func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'motor_anuncio')
        # Run the actual patched function: classification and health fallback must
        # never be consulted, even when legacy selectors would choose AdMob.
        module = ast.Module(body=[func], type_ignores=[])
        env = {'MOTOR_VAST': 'vast'}
        exec(compile(ast.fix_missing_locations(module), '<patched original>', 'exec'), env)
        for profile in ('mobile', 'android-tv', 'google-tv', 'box', 'stick', 'projector', 'unknown'):
            with self.subTest(profile=profile):
                env['perfil_dispositivo'] = lambda: (profile, '')
                self.assertEqual(env['motor_anuncio'](), ('vast', 'Modo de teste: somente VAST'))

    def test_original_preroll_routes_to_vast_without_admob_fallback(self):
        tree = ast.parse(self.routing)
        candidates = [n for n in tree.body if isinstance(n, ast.FunctionDef)
                      and n.name in ('motor_anuncio', 'tocar_anuncio')]
        self.assertEqual(len(candidates), 2)
        exec_tree = ast.Module(body=candidates, type_ignores=[])
        calls = []
        env = {'MOTOR_VAST': 'vast', 'ATIVIDADE_ABERTURA': 'open',
               'android': lambda: True, 'perfil_dispositivo': lambda: ('mobile', ''),
               'tocar_anuncio_de_video': lambda log: calls.append('vast') or False,
               'xbmc': types.SimpleNamespace(executebuiltin=lambda *a: self.fail('AdMob launched'))}
        exec(compile(ast.fix_missing_locations(exec_tree), '<patched original>', 'exec'), env)
        # No-fill/error is returned to the caller; there is no fallback AdMob.
        env['perfil_dispositivo'] = lambda: (_ for _ in ()).throw(RuntimeError('must not classify'))
        self.assertFalse(env['tocar_anuncio']('preroll'))
        self.assertEqual(calls, ['vast'])
        self.assertFalse(env['tocar_anuncio']('open'))
        self.assertEqual(calls, ['vast'])

    def test_wrappers_impressions_after_start_and_resume_filter(self):
        m = self.module()
        fixture = (ROOT / 'smartedtv/testdata/vast-with-ad.xml').read_text()
        wrapper = '<VAST><Ad><Wrapper><Impression>https://track.invalid/i?[CACHEBUSTING]</Impression><VASTAdTagURI>https://example.invalid/second</VASTAdTagURI></Wrapper></Ad></VAST>'
        second = '<VAST><Ad><Wrapper><Impression>https://track.invalid/j?[CACHEBUSTER]</Impression><VASTAdTagURI>https://example.invalid/inline</VASTAdTagURI></Wrapper></Ad></VAST>'
        responses = {TAG: wrapper, 'https://example.invalid/second': second, 'https://example.invalid/inline': fixture}
        events, clock = [], [0.0]
        m._disparar_eventos = lambda urls: events.extend(urls)
        m._arquivo_atual = lambda: 'vod'
        m._tocar = lambda url, log: self.assertEqual(events, []) or True
        m._aguardar_anuncio_tocar = lambda *a, **k: self.assertEqual(events, []) or True
        m._agora = lambda: clock[0]
        m._player_tocando_video = lambda: clock[0] < 3.0
        m._posicao_e_duracao = lambda: (min(clock[0] * 10, 30), 30)
        m._garantir_tela_cheia = lambda: None
        result = m.exibir(baixar_tag=lambda u: responses[u], dormir=lambda t: clock.__setitem__(0, clock[0] + t))
        self.assertTrue(result['exibido'], result)
        self.assertEqual(len([u for u in events if 'track.invalid/i' in u]), 1)
        self.assertEqual(len([u for u in events if 'track.invalid/j' in u]), 1)
        self.assertTrue(any('track/impression?' in u for u in events))
        sent = []
        m.baixar = lambda url, timeout: sent.append(url) or b'ok'
        m.disparar(['https://track.invalid/?a=[CACHEBUSTER]&b=[CACHEBUSTING]'])
        self.assertRegex(sent[0], r'a=\d{8}&b=\d{8}')
        if os.environ.get('ORIGINAL_APK'):
            m.extrair_url_real_do_proxy = lambda url: ''
            m._proxy_local_inativo = lambda url: False
            candidates = m._candidatos_restauracao({'caminho': 'https://video.invalid/movie',
                'plugin_path': 'plugin://player/choose', 'url_real': '', 'ao_vivo': False})
            self.assertEqual(candidates, ['https://video.invalid/movie'])
        else:
            self.assertEqual(m._candidatos_restauracao({'caminhos': ['plugin://menu', 'https://video']}), ['https://video'])

    def test_cyclic_wrapper_and_nofill_never_play_or_emit_impressions(self):
        m = self.module()
        events = []
        m._disparar_eventos = lambda urls: events.extend(urls)
        m._tocar = lambda *a: self.fail('should not play')
        cycle = '<VAST><Ad><Wrapper><Impression>https://track.invalid/i</Impression><VASTAdTagURI>' + TAG.replace('&', '&amp;') + '</VASTAdTagURI></Wrapper></Ad></VAST>'
        result = m.exibir(baixar_tag=lambda url: cycle)
        self.assertEqual(result['motivo'], 'wrapper-invalido')
        self.assertFalse(result['exibido'])
        self.assertEqual(events, [])
        result = m.exibir(baixar_tag=lambda url: '<VAST/>')
        self.assertFalse(result['exibido'])
        self.assertEqual(events, [])

    def test_stall_and_duration_watchdogs(self):
        m = self.module()
        clock = [0.0]
        m._agora = lambda: clock[0]
        m._arquivo_atual = lambda: 'vod'
        m._aguardar_anuncio_tocar = lambda *a, **k: True
        m._disparar_eventos = lambda urls: None
        m._garantir_tela_cheia = lambda: None
        m._player_tocando_video = lambda: True
        m.xbmc = types.SimpleNamespace(Player=lambda: types.SimpleNamespace(stop=lambda: None))
        m._posicao_e_duracao = lambda: (0, 1)
        sleeper = lambda t: clock.__setitem__(0, clock[0] + t)
        ad = {'url': 'https://ad', 'duracao': 1, 'impressao': [], 'eventos': {}}
        result = m.reproduzir(ad, tocar=lambda *a: True, dormir=sleeper)
        self.assertEqual(result['motivo'], 'sem-avanco')
        self.assertGreaterEqual(clock[0], 3)
        self.assertLess(clock[0], 3.2)
        clock[0] = 0
        m._posicao_e_duracao = lambda: (clock[0] / 100, 1)
        result = m.reproduzir(ad, tocar=lambda *a: True, dormir=sleeper)
        self.assertEqual(result['motivo'], 'duracao-excedida')
        self.assertGreaterEqual(clock[0], 6)
        self.assertLess(clock[0], 6.2)


if __name__ == '__main__':
    unittest.main()
