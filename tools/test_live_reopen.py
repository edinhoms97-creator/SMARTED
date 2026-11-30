#!/usr/bin/env python3
"""Controlled fresh-open tests, not physical/native playback proof."""
import ast,importlib.util,sys,threading,types,unittest
from pathlib import Path
from patch_live_reopen import live_transform,monitor_transform,BASE_HELPER
ROOT=Path(__file__).resolve().parents[1]

class Item:
    def __init__(self,path='',**kw):self.path=path;self.props={'http-reconnect':'true','inputstream':'inputstream.adaptive','User-Agent':'original-agent'}
    def getPath(self):return self.path
    def setProperty(self,k,v):self.props[k]=v
    def getProperty(self,k):return self.props.get(k,'')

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
                h.live.monitor_event(h.monitor,'started')
                if h.mode=='error':
                    h.playing=False;h.path=''
                    for p in list(h.players):
                        if hasattr(p,'onPlayBackError'):p.onPlayBackError()
                    return
                for p in list(h.players):
                    if hasattr(p,'onAVStarted'):p.onAVStarted()
                h.live.monitor_event(h.monitor,'av')
            if h.playing:h.position+=ms/1000.
        self.kodi=types.SimpleNamespace(Player=Player,PlayList=Playlist,PLAYLIST_VIDEO=1,sleep=sleep,
             getInfoLabel=lambda label:('320' if 'width' in label else 'h264') if mode!='loading-only' else '')
        self.logs=[]
        saved={k:sys.modules.get(k) for k in ('xbmc','xbmcgui','vast_live','smart_ads')}
        sys.modules.update(xbmc=self.kodi,xbmcgui=types.SimpleNamespace(ListItem=Item),smart_ads=types.SimpleNamespace(monitor=lambda:self.monitor))
        try:
            spec=importlib.util.spec_from_file_location('vast_live',BASE_HELPER);v=importlib.util.module_from_spec(spec);sys.modules['vast_live']=v;spec.loader.exec_module(v)
            spec=importlib.util.spec_from_file_location('live_reopen',ROOT/'android-build/live-reopen/live_reopen.py');self.live=importlib.util.module_from_spec(spec);spec.loader.exec_module(self.live)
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

class Tests(unittest.TestCase):
    def test_three_cycles_fresh_stop_then_one_open_full_original_parameters_real_progress(self):
        for _ in range(3):
            h=Harness();self.assertTrue(h.cycle())
            plays=[c for c in h.calls if isinstance(c,tuple)]
            self.assertEqual(len(plays),1);self.assertEqual(plays[0][1],h.url)
            self.assertLess(h.calls.index('stop'),h.calls.index(plays[0]));self.assertEqual(plays[0][2]['ResumeTime'],'0')
            self.assertEqual(plays[0][2]['http-reconnect'],'true');self.assertEqual(plays[0][2]['inputstream'],'inputstream.adaptive')
            self.assertTrue(any('channel-video-confirmed' in l for l in h.logs));self.assertGreaterEqual(h.position,.5)
    def test_later_channel_start_even_same_url_is_not_exempt(self):
        h=Harness();self.assertTrue(h.cycle());self.assertEqual(h.monitor._live_reopen_token['phase'],'consumed')
        self.assertTrue(h.live.monitor_event(h.monitor,'av')) # same native open duplicate callback
        self.assertFalse(h.live.monitor_event(h.monitor,'started')) # subsequent selection
        self.assertIsNone(h.monitor._live_reopen_token)
        self.assertFalse(h.live.monitor_event(h.monitor,'av'))
    def test_foreign_selection_never_consumes_skip(self):
        h=Harness();self.assertTrue(h.cycle());h.path='https://channel.test/different.m3u8'
        self.assertFalse(h.live.monitor_event(h.monitor,'started'));self.assertFalse(h.live.monitor_event(h.monitor,'av'))
    def test_delayed_ad_end_does_not_clear_active_channel_state(self):
        h=Harness();self.assertTrue(h.cycle());self.assertTrue(h.live.monitor_event(h.monitor,'terminal'))
        h.playing=False;self.assertFalse(h.live.monitor_event(h.monitor,'terminal'))
    def test_loading_without_native_video_is_not_success_or_retry(self):
        h=Harness('loading-only');self.assertFalse(h.cycle());self.assertEqual(sum(isinstance(c,tuple) for c in h.calls),1)
        self.assertIsNone(h.monitor._live_reopen_token);self.assertTrue(any('no-native-av-video' in l for l in h.logs))
    def test_real_native_error_and_exception_are_logged_not_masked(self):
        for mode in ('error','raise'):
            h=Harness(mode);self.assertFalse(h.cycle());self.assertIsNone(h.monitor._live_reopen_token)
            self.assertTrue(any('error' in l.lower() or 'rejected' in l for l in h.logs))
    def test_unreleased_ad_never_opens_channel(self):
        h=Harness('release-failure')
        # Explicitly keep ad marked playing throughout stop acknowledgement.
        h.playing=True;h.path='https://ad.test/ad.mp4';saved={'route':h.url,'original_path':h.url,'item':h.item}
        result=[];t=threading.Thread(target=lambda:result.append(h.live.reopen(saved,h.path,log=h.logs.append,agora=lambda:h.now)));t.start();t.join(2)
        self.assertEqual(result,[False]);self.assertFalse(any(isinstance(c,tuple) for c in h.calls))
    def test_preserve_entire_vast_playback_tracking_and_failure_restore(self):
        original=BASE_HELPER.read_text();updated=live_transform(original)
        a=next(n for n in ast.parse(original).body if isinstance(n,ast.FunctionDef) and n.name=='reproduzir_live')
        b=next(n for n in ast.parse(updated).body if isinstance(n,ast.FunctionDef) and n.name=='reproduzir_live')
        self.assertEqual(ast.get_source_segment(original,a),ast.get_source_segment(updated,b))
        self.assertIn("if receipt.get('motivo') == 'concluido' and receipt.get('live_native_end_confirmed'):",updated)
        self.assertIn('confirmed = vast.restaurar(estado',updated) # original errors/no-fill remain original
    def test_monitor_ast_and_vod_admob_rules_untouched_when_no_token(self):
        # Full exact APK source is also checked by builder in CI.
        import json
        source=json.loads((ROOT/'tools/fixtures/live-vast-current-contracts.json').read_text())['MonitorPreRoll']
        updated=monitor_transform(source)
        self.assertIn('self._live_reopen_window_handled = False',updated)
        self.assertIn("if monitor_event(self, 'started'):",updated)
    def test_mainthread_refuses_without_player_calls(self):
        h=Harness();self.assertFalse(h.live.reopen({'route':h.url},'ad',log=h.logs.append));self.assertEqual(h.calls,[])

if __name__=='__main__':unittest.main()
