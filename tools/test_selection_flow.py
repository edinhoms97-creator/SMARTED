#!/usr/bin/env python3
"""Controlled selection + actual pinned XML/tracking/native-observer code.
No network, Kodi runtime, Android playback or real pixels are used.
"""
import ast
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import types
import unittest
from unittest.mock import patch
import zipfile
from patch_selection_flow import provider, smart, ao, PREFIX, ENTRY
from patch_brazuca_resolver import unpack

BASE = os.environ.get('SELECTION_BASE_APK')
if BASE:
    with zipfile.ZipFile(BASE) as z:
        SOURCES = {n:dict(source=z.read(n).decode()) for n in z.namelist() if n.startswith(PREFIX) and n.endswith('.py')}
        text,_=unpack(z.read(ENTRY).decode())
        SOURCES[ENTRY] = dict(owners={n.name:ast.get_source_segment(text,n) for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name in ('playlist','player_normal')})
else:
    SOURCES = json.loads(Path('.cache/selection-flow/sources.json').read_text())
ROOT=Path(__file__).resolve().parent.parent
INLINE='''<VAST version="3.0"><Ad id="fixture"><InLine><AdSystem>fixture</AdSystem><AdTitle>fixture</AdTitle><Impression>https://fixture.invalid/impression</Impression><Creatives><Creative><Linear><Duration>00:00:04</Duration><TrackingEvents>%s</TrackingEvents><MediaFiles><MediaFile type="video/mp4" width="1280" height="720">https://fixture.invalid/ad.mp4?session=1</MediaFile></MediaFiles></Linear></Creative></Creatives></InLine></Ad></VAST>''' % ''.join('<Tracking event="%s">https://fixture.invalid/%s</Tracking>'%(x,x) for x in ('start','firstQuartile','midpoint','thirdQuartile','complete','skip'))
WRAPPER='''<VAST><Ad><Wrapper><VASTAdTagURI>https://fixture.invalid/inline</VASTAdTagURI><Impression>https://fixture.invalid/wrapper-impression</Impression><Creatives><Creative><Linear><TrackingEvents><Tracking event="complete">https://fixture.invalid/wrapper-complete</Tracking></TrackingEvents></Linear></Creative></Creatives></Wrapper></Ad></VAST>'''


class Lab:
    def __init__(self):
        self.tmp=tempfile.TemporaryDirectory();self.props={};self.t=0.;self.path='';self.playing=False;self.position=0.;self.observers=[];self.sent=[];self.requests=[];self.content=[];self.mode='complete';self.doc=INLINE;self.logs=[];self.pending=False;self.terminal_sent=False
        lab=self
        class Player:
            def __init__(self):
                self.creator=threading.get_ident();lab.observers.append(self)
            def getPlayingFile(self):return lab.path
            def isPlayingVideo(self):return lab.playing
            def isPlaying(self):return lab.playing
            def getTime(self):return lab.position
            def getTotalTime(self):return 4.
            def stop(self):lab.playing=False;lab.path=''
        class Window:
            def __init__(self,*a):pass
            def setProperty(self,k,v):lab.props[k]=v
            def getProperty(self,k):return lab.props.get(k,'')
        self.xbmc=types.SimpleNamespace(Player=Player,Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False),sleep=self.sleep,LOGINFO=1,LOGWARNING=2,log=lambda s,*a:self.logs.append(s),getInfoLabel=lambda key:'1280' if 'width' in key else '',getCondVisibility=lambda key:False,executebuiltin=lambda *a:None)
        self.mods={'xbmc':self.xbmc,'xbmcgui':types.SimpleNamespace(Window=Window),'xbmcvfs':types.SimpleNamespace(translatePath=lambda s:str(Path(self.tmp.name)/s.replace('special://',''))),'smart_ads':types.SimpleNamespace(vip_ativo=lambda:False,VAST_TAG_PADRAO='https://vast.yomeno.xyz/vast?spot_id=1508180')}
        self.patcher=patch.dict(sys.modules,self.mods);self.patcher.start()
        self.vast=types.ModuleType('ads_vast');exec(compile(SOURCES[PREFIX+'ads_vast.py']['source'],'<pinned-engine>','exec'),self.vast.__dict__)
        self.live=types.ModuleType('vast_live');exec(compile(SOURCES[PREFIX+'vast_live.py']['source'],'<pinned-live>','exec'),self.live.__dict__)
        sys.modules['ads_vast']=self.vast;sys.modules['vast_live']=self.live
        self.gate=self.load_gate('selection_vast');sys.modules['selection_vast']=self.gate
        self.vast._agora=lambda:self.t
        self.vast.baixar=self.download
        self.vast.disparar=lambda urls:self.sent.extend(urls) or len(urls)
        self.vast._tocar=self.play
        self.vast._garantir_tela_cheia=lambda:None
        self.vast._audio_sem_quadro_video=lambda:False
        self.vast.tag_configurada=lambda default:default
    def load_gate(self,name):
        mod=types.ModuleType(name);mod.__file__=str(ROOT/'android-build/selection-flow/selection_vast.py');exec(compile(Path(mod.__file__).read_text(),mod.__file__,'exec'),mod.__dict__);return mod
    def close(self):
        self.patcher.stop()
        for k in ('ads_vast','vast_live','selection_vast'):sys.modules.pop(k,None)
        self.tmp.cleanup()
    def download(self,url):
        self.requests.append(url)
        if self.mode=='request-error':raise TimeoutError()
        if self.doc==WRAPPER and url.endswith('/inline'):return INLINE.encode()
        return self.doc.encode()
    def play(self,url,log=None):
        if self.mode=='refused':return False
        if self.mode=='no-start':return True
        self.path=url;self.playing=True;self.position=0;self.pending=True;self.terminal_sent=False;return True
    def emit(self,name):
        for p in list(self.observers):
            if p.creator==threading.get_ident():
                f=getattr(p,name,None)
                if f:f()
    def sleep(self,ms):
        self.t+=ms/1000.
        if self.pending:
            self.pending=False;self.emit('onAVStarted')
        if self.playing:
            self.position+=ms/1000.
            if not self.terminal_sent and self.mode in ('complete','skip','player-error') and self.position>=4:
                self.terminal_sent=True;self.playing=False
                self.emit({'complete':'onPlayBackEnded','skip':'onPlayBackStopped','player-error':'onPlayBackError'}[self.mode])
    def select(self,label,token=None,gate=None):
        gate=gate or self.gate
        token=token or gate.begin()
        marker=object()
        def native(item,**kw):
            self.content.append((label,token,item,kw,len(self.requests),list(self.sent)));self.path=label;self.playing=True;return marker
        item=object()
        result=gate.handoff(token,native,item,headers='unchanged')
        assert result is marker and self.content[-1][2] is item and self.content[-1][3]=={'headers':'unchanged'}
        return token


class Tests(unittest.TestCase):
    def setUp(self):
        self.args=patch.object(sys,'argv',['plugin://plugin.video.BrazucaPlay.Matrix','1','?mode=16']);self.args.start();self.lab=Lab()
    def tearDown(self):self.lab.close();self.args.stop()
    def test_sequence_each_explicit_selection_before_content(self):
        l=self.lab;tokens=[]
        for name in ('movie-A','movie-B','episode-1','channel-A','channel-B','channel-A','movie-A'):
            before=len(l.requests);tokens.append(l.select(name));self.assertEqual(len(l.requests),before+1);self.assertEqual(l.content[-1][4],len(l.requests))
        self.assertEqual(len(set(tokens)),7)
    def test_same_selection_and_automatic_resume_no_new_request(self):
        l=self.lab;t=l.select('channel-A');n=len(l.requests)
        l.select('channel-A',t);self.assertEqual(len(l.requests),n)
        route=l.gate.resume_route('plugin://plugin.video.BrazucaPlay.Matrix/?mode=16&url=a%2Fb%3Ftoken%3D1')
        self.assertIn('mode=16&url=a%2Fb%3Ftoken%3D1&smarted_vast_resume='+t,route)
        with patch.object(sys,'argv',['plugin://plugin.video.BrazucaPlay.Matrix','1','?'+route.split('?',1)[1]]):
            other=l.load_gate('another-interpreter');self.assertEqual(other.begin(),t);l.select('channel-A',t,other)
        self.assertEqual(len(l.requests),n)
        self.assertEqual(l.gate.resume_route('https://x.invalid/live?token=1|Header=a'),'https://x.invalid/live?token=1|Header=a')
    def test_all_terminal_paths_next_selection_not_blocked(self):
        l=self.lab
        for mode in ('request-error','refused','no-start','skip','player-error','timeout','complete'):
            l.mode=mode;t=l.select('channel-'+mode);l.mode='complete';n=len(l.requests);l.select('next-'+mode);self.assertEqual(len(l.requests),n+1);self.assertFalse(l.gate.current(t))
    def test_no_inventory_has_no_impression_and_next_request(self):
        l=self.lab;l.doc='<VAST version="3.0"/>';l.select('movie-A');self.assertFalse(l.sent);l.doc=INLINE;l.select('channel-B');self.assertTrue(any('/impression' in s for s in l.sent))
    def test_wrapper_impression_quartiles_complete_real_code_controlled_events(self):
        l=self.lab;l.doc=WRAPPER;l.select('movie-A')
        self.assertEqual(len(l.requests),2)
        for event in ('impression','wrapper-impression','start','firstQuartile','midpoint','thirdQuartile','complete','wrapper-complete'):
            self.assertTrue(any(s.endswith('/'+event) for s in l.sent),event)
    def test_http_xml_success_without_native_start_is_not_impression(self):
        l=self.lab;l.mode='no-start';l.select('movie-A');self.assertFalse(any(s.endswith('/impression') or s.endswith('/complete') for s in l.sent))
    def test_stop_error_timeout_cannot_complete(self):
        l=self.lab
        for mode in ('skip','player-error','timeout','no-start','refused'):
            l.mode=mode;l.sent.clear();l.select(mode);self.assertFalse(any(s.endswith('/complete') for s in l.sent),mode)
    def test_stale_resolver_and_callbacks_cannot_change_new_selection(self):
        l=self.lab;old=l.select('channel-A');observers=list(l.observers);new=l.select('movie-B');before=(len(l.requests),len(l.content),dict(l.props))
        for obs in observers:
            for event in ('onAVStarted','onPlayBackEnded','onPlayBackStopped','onPlayBackError'):
                callback=getattr(obs,event,None)
                if callback:callback()
        with self.assertRaises(SystemExit):l.gate.handoff(old,lambda:None)
        self.assertEqual((len(l.requests),len(l.content),dict(l.props)),before);self.assertTrue(l.gate.current(new))
    def test_new_selection_during_download_cancels_old_and_not_new(self):
        l=self.lab;entered=threading.Event();release=threading.Event();original=l.download;old=l.gate.begin();errors=[]
        def download(url):entered.set();release.wait(3);return original(url)
        l.vast.baixar=download
        def run():
            try:l.gate.handoff(old,lambda:l.content.append('OLD'))
            except SystemExit:errors.append('superseded')
        t=threading.Thread(target=run);t.start();self.assertTrue(entered.wait(2));new=l.gate.begin();release.set();t.join(4);self.assertFalse(t.is_alive());self.assertEqual(errors,['superseded']);self.assertFalse(l.content);l.vast.baixar=original;l.select('movie-B',new)
    def test_thread_start_failure_fails_open_next_selection_tries(self):
        l=self.lab;token=l.gate.begin();native=[]
        with patch.object(threading.Thread,'start',side_effect=RuntimeError('controlled')):l.gate.handoff(token,lambda:native.append(True))
        self.assertEqual(native,[True]);l.select('next');self.assertEqual(len(l.requests),1)
    def test_vip_never_requests(self):
        self.lab.mods['smart_ads'].vip_ativo=lambda:True;self.lab.select('VIP');self.assertFalse(self.lab.requests)
    def test_old_image_watcher_cannot_reopen_same_path_after_new_selection(self):
        l=self.lab
        module=types.ModuleType('ao_vivo')
        exec(compile(ao(SOURCES[PREFIX+'ao_vivo.py']['source']),'<patched-watcher>','exec'),module.__dict__)
        l.gate.begin();l.path='https://fixture.invalid/live.ts';l.playing=True
        player=l.xbmc.Player();watch=module._vigia_novo(player,l.path)
        self.assertTrue(module._vigia_valido(watch))
        l.gate.begin()  # Identical path/native flags, different explicit selection.
        self.assertFalse(module._vigia_valido(watch))
        actions=[]
        self.assertFalse(module._vigia_acao(watch,lambda:actions.append(True)))
        self.assertFalse(module._tocar_de_novo(l.path,_vigia=watch));self.assertFalse(actions)
    def test_stale_resume_cannot_handoff_after_new_selection(self):
        l=self.lab;old=l.select('channel-A');l.select('movie-B');count=len(l.requests)
        with patch.object(sys,'argv',['plugin://addon','1','?smarted_vast_resume='+old]):
            gate=l.load_gate('late-resume');token=gate.begin()
            with self.assertRaises(SystemExit):gate.handoff(token,lambda:None)
        self.assertEqual(len(l.requests),count)
    def test_screen_height_media_choice_is_preserved(self):
        l=self.lab;l.xbmc.getInfoLabel=lambda key:'720' if key=='System.ScreenHeight' else ''
        select=l.vast.escolher_anuncio;heights=[]
        def chosen(xml,height=0):heights.append(height);return select(xml,height)
        l.vast.escolher_anuncio=chosen;l.select('movie-A');self.assertEqual(heights,[720])
    def test_provider_hooks_cover_all_nine_native_handoffs_only(self):
        source='\n\n'.join(SOURCES[ENTRY]['owners'].values());updated,counts=provider(source);self.assertEqual(sum(counts.values()),9)
        t=ast.parse(updated)
        for f in t.body:
            calls=[x for x in ast.walk(f) if isinstance(x,ast.Call)]
            self.assertEqual(sum(ast.unparse(x.func)=='_smarted_selection_vast.begin' for x in calls),1)
            self.assertEqual(sum(ast.unparse(x.func)=='_smarted_selection_vast.handoff' for x in calls),counts[f.name])
    def test_monitor_callbacks_not_selection_owners_and_reconnect_marker(self):
        updated=smart(SOURCES[PREFIX+'smart_ads.py']['source']);self.assertIn('if selection_vast.content_active():',updated)
        self.assertNotIn('selection_vast.begin(',updated);self.assertIn('selection_vast.resume_route(alvo)',ao(SOURCES[PREFIX+'ao_vivo.py']['source']))


if __name__=='__main__':unittest.main(verbosity=2)
