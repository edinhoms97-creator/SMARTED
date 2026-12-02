#!/usr/bin/env python3
"""Actual movie gate/engine/tracking with controlled native media callbacks.
Per-category reports are simulations, NOT real TV Box/production ad playback.
"""
import ast,io,json,os,sys,tempfile,threading,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_episode_vast as p

CANDIDATE=os.environ.get('EPISODE_CANDIDATE_APK')
BASE=os.environ.get('EPISODE_BASE_APK')
if CANDIDATE:os.environ['SELECTION_BASE_APK']=CANDIDATE
# Original test fixture supplies real engine code but fake media/network/events.
from test_selection_flow import Lab


def sources():
 if CANDIDATE:
  with zipfile.ZipFile(CANDIDATE) as z:
   result={n:z.read(p.PREFIX+n).decode() for n in ('smart_ads.py','selection_vast.py','live_return.py')}
   result['episode_vast.py']=(Path('android-build/episode-vast/episode_vast.py').read_text() if os.environ.get('EPISODE_BASELINE') else result['smart_ads.py'].split(p.EMBED_MARKER,1)[1])
   return result
 d=json.loads(Path('.cache/vod-coverage/inspection.json').read_text())['sources']
 return {n:p.transform(n,d[p.PREFIX+n]) for n in ('smart_ads.py','selection_vast.py')}|{'episode_vast.py':Path('android-build/episode-vast/episode_vast.py').read_text(),'live_return.py':Path('.cache/vast-external-only/reference/live_return.py').read_text()}

SRC=sources()
REPORT={}
CASES={'series':'resolver1_episodes=series/1','animes':'https://animesonlinecc.to/episodio/jojo-1/', 'desenhos':'bunnycdn_episodes=desenhos/1','doramas':'doramas_resolver1=dorama/1','novelas':'novelas_play=novela/1'}

def route(value):
 from urllib.parse import urlencode
 return 'plugin://plugin.video.BrazucaPlay.Matrix/?'+urlencode({'mode':16,'url':value,'name':'Original episode'})

class EpisodeTests(unittest.TestCase):
 def setUp(self):
  self.argv=patch.object(sys,'argv',['service.smarted.bootstrap','-1','']);self.argv.start();self.addCleanup(self.argv.stop)
  self.ui=patch.dict(sys.modules,{'vast_ui':types.SimpleNamespace(without_busy=lambda:lambda fn:fn,busy_wait=lambda wait:wait)})
  self.ui.start();self.addCleanup(self.ui.stop)
  self.lab=Lab();self.addCleanup(self.lab.close);l=self.lab
  self.mobile=False;self.vip=False;l.mods['smart_ads'].usar_vast=lambda:not self.mobile;l.mods['smart_ads'].vip_ativo=lambda:self.vip
  self.gate=types.ModuleType('selection_vast');self.gate.__file__=str(Path(l.tmp.name)/'selection_vast.py');exec(SRC['selection_vast.py'],self.gate.__dict__);sys.modules['selection_vast']=self.gate;l.gate=self.gate
  self.helper=types.ModuleType('episode_vast');exec(SRC['episode_vast.py'],self.helper.__dict__);sys.modules['episode_vast']=self.helper;self.addCleanup(lambda:sys.modules.pop('episode_vast',None))
  live=types.ModuleType('live_return');exec(SRC['live_return.py'],live.__dict__);sys.modules['live_return']=live;self.addCleanup(lambda:sys.modules.pop('live_return',None))
  self.calls=[];self.folder='';self.tvshow='';lab=self
  self.events=[];original_emit=l.emit
  def emit(name):self.events.append(name);return original_emit(name)
  l.emit=emit
  class Item:
   def __init__(self,path,original):self.path=path;self.props={'original_listitem_url':original,'headers':'Original headers','inputstream':'inputstream.adaptive'}
   def getPath(self):return self.path
   def getProperty(self,key):return self.props.get(key,'')
   def setProperty(self,key,val):self.props[key]=val
  self.Item=Item;self.item=None
  class Playlist:
   def getposition(self):return 0
   def __getitem__(self,index):return lab.item
   def clear(self):lab.calls.append('clear')
   def add(self,path,item):self.path=path;self.item=item;lab.calls.append(('add',path,item))
  class Player(l.xbmc.Player):
   def getPlayingItem(self):return lab.item
   def stop(self):lab.calls.append(('stop',l.path));super().stop()
   def play(self,playlist):
    lab.calls.append(('play',playlist.path,playlist.item));lab.item=playlist.item;l.path=playlist.item.path;l.playing=True
  l.xbmc.Player=Player;l.xbmc.PlayList=lambda *a:Playlist();l.xbmc.PLAYLIST_VIDEO=1
  l.xbmc.getInfoLabel=lambda label:self.folder if label=='Container.FolderPath' else self.tvshow if label=='VideoPlayer.TVShowTitle' else ''
  self.scope={'usar_vast':lambda:not self.mobile,'_e_video':lambda player:False,'on_av_started':self.helper.on_av_started}
  node=next(n for n in ast.walk(ast.parse(SRC['smart_ads.py'])) if isinstance(n,ast.FunctionDef) and n.name=='_talvez_mostrar')
  exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual-monitor>','exec'),self.scope)
  self.watches=[];self.mon=types.SimpleNamespace(sessao=1,_em_vast=False,log=lambda message:l.logs.append(message),_caminho=lambda:l.path,_vigiar_imagem=lambda path:self.watches.append(path))
 def select_episode(self,kind='animes',number=1):
  value=CASES[kind] if number==1 else CASES[kind]+str(number)
  path='https://content.invalid/%s/%d.m3u8?token=original|User-Agent=Exact'%(kind,number)
  self.item=self.Item(path,route(value));self.lab.path=path;self.lab.playing=True;self.mon.sessao+=1
  return self.item
 def monitor(self):self.scope['_talvez_mostrar'](self.mon)
 def join(self):
  state=getattr(self.mon,'_episode_vast_pending',None)
  self.assertIsNotNone(state);state['thread'].join(5);self.assertFalse(state['thread'].is_alive());self.assertTrue(state['finished']);return state
 def plays(self):return [x for x in self.calls if isinstance(x,tuple) and x[0]=='play']
 def assert_category(self,category):
  original=self.select_episode(category);self.monitor();state=self.join()
  self.assertEqual(len(self.lab.requests),1);self.assertEqual(len(self.plays()),1)
  self.assertTrue(self.lab.playing);self.assertEqual(self.lab.path,original.path)
  self.assertIs(self.plays()[0][2],original);self.assertEqual(original.getProperty('headers'),'Original headers')
  self.assertTrue(self.plays()[0][1].startswith(route(CASES[category])+'&smarted_vast_resume='))
  self.assertTrue(any(u.endswith('/impression') for u in self.lab.sent));self.assertTrue(any(u.endswith('/complete') for u in self.lab.sent))
  stop_indices=[i for i,c in enumerate(self.calls) if isinstance(c,tuple) and c[0]=='stop']
  play_index=next(i for i,c in enumerate(self.calls) if isinstance(c,tuple) and c[0]=='play')
  self.assertGreaterEqual(len(stop_indices),2);self.assertLess(max(stop_indices),play_index)
  self.mon.sessao+=1;self.monitor();self.monitor();self.assertEqual(len(self.lab.requests),1)
  self.assertEqual(len(self.plays()),1)
  self.assertIn('onAVStarted',self.events);self.assertIn('onPlayBackEnded',self.events)
  REPORT[category]={'mode':'controlled real engine, simulated network/native callbacks','request_count':len(self.lab.requests),'ad_native_started':'onAVStarted' in self.events,'ad_native_ended':'onPlayBackEnded' in self.events,'ad_release_before_content':max(stop_indices)<play_index,'correct_item':self.plays()[0][2] is original,'content_playing':self.lab.playing,'duplicate_request':False,'physical_test':False}
 def test_series_episode(self):self.assert_category('series')
 def test_anime_jojo_episode(self):self.assert_category('animes')
 def test_desenho_episode(self):self.assert_category('desenhos')
 def test_dorama_episode(self):self.assert_category('doramas')
 def test_novela_episode(self):self.assert_category('novelas')
 def test_next_manual_episode_and_same_episode_manual_selection_are_new(self):
  self.select_episode();self.monitor();self.join()
  self.select_episode(number=2);self.monitor();self.join()
  self.select_episode(number=2);self.monitor();self.join()
  self.assertEqual(len(self.lab.requests),3);self.assertEqual(len(self.plays()),3)
 def test_gate_already_attempted_episode_never_gets_fallback_ad(self):
  item=self.select_episode('animes');uri=item.getProperty('original_listitem_url');parts=uri.split('?',1)
  with patch.object(sys,'argv',[parts[0],'1','?'+parts[1]]):
   token=self.gate.begin();self.gate.handoff(token,lambda *a:(setattr(self.lab,'path',item.path),setattr(self.lab,'playing',True)),1,True,item)
  self.assertEqual(item.getProperty(self.helper.OWNER),'')  # resolver/ListItem left exactly as original
  self.monitor();self.assertFalse(hasattr(self.mon,'_episode_vast_pending'));self.assertEqual(len(self.lab.requests),1)
 def test_no_inventory_and_errors_release_episode_without_false_completion(self):
  for mode in ('empty','request-error','refused','no-start','player-error','timeout','skip'):
   with self.subTest(mode=mode):
    self.select_episode('series',len(self.lab.requests)+1);self.lab.sent.clear()
    self.lab.mode='complete' if mode=='empty' else mode
    olddoc=self.lab.doc
    if mode=='empty':self.lab.doc='<VAST version="3.0"/>'
    count=len(self.plays());self.monitor();self.join();self.lab.doc=olddoc
    self.assertEqual(len(self.plays()),count+1);self.assertFalse(any(u.endswith('/complete') for u in self.lab.sent))
    n=len(self.lab.requests);self.monitor();self.assertEqual(len(self.lab.requests),n)
 def test_mobile_admob_is_not_touched_for_any_episode(self):
  self.mobile=True
  for category in CASES:
   item=self.select_episode(category);uri=item.getProperty('original_listitem_url').split('?',1)
   with patch.object(sys,'argv',[uri[0],'1','?'+uri[1]]):
    token=self.gate.begin();native=[];self.gate.handoff(token,lambda *a:native.append(a),1,True,item)
   self.assertEqual(native,[(1,True,item)]);self.assertEqual(item.getProperty(self.helper.OWNER),'')
   self.monitor();self.assertFalse(hasattr(self.mon,'_episode_vast_pending'))
  self.assertEqual(self.lab.requests,[])
 def test_vip_never_requests_and_pending_activation_releases_episode(self):
  self.vip=True;self.select_episode();self.monitor();self.assertFalse(hasattr(self.mon,'_episode_vast_pending'));self.assertEqual(self.lab.requests,[])
  self.vip=False;self.select_episode(number=2)
  old=self.lab.xbmc.sleep
  def sleep(ms):self.vip=True;old(ms)
  self.lab.xbmc.sleep=sleep;self.monitor();self.join();self.assertEqual(self.lab.requests,[]);self.assertTrue(self.lab.playing)
 def test_movies_and_live_keep_original_gate_no_episode_worker(self):
  for value,mode in [('movie2=movie','16'),('resolver2_mv=movie','16'),('https://live.invalid/canal.ts','11'),('chresolver1=channel','16')]:
   self.item=self.Item('https://content.invalid/approved.mp4',route(value).replace('mode=16','mode='+mode));self.lab.path=self.item.path;self.lab.playing=True
   uri=self.item.getProperty('original_listitem_url').split('?',1)
   with patch.object(sys,'argv',[uri[0],'1','?'+uri[1]]):
    token=self.gate.begin();self.gate.handoff(token,lambda *a:None,1,True,self.item)
   self.monitor();self.assertEqual(self.item.getProperty(self.helper.OWNER),'');self.assertFalse(hasattr(self.mon,'_episode_vast_pending'))
  self.assertEqual(len(self.lab.requests),4);self.assertEqual(self.plays(),[])
 def test_direct_episode_urls_require_category_or_show_metadata(self):
  direct=route('https://content.invalid/raw.m3u8');self.assertFalse(self.helper.eligible(direct))
  for mode in (22,25,27,28,31):
   folder='plugin://plugin.video.BrazucaPlay.Matrix/?mode='+str(mode)+'&url=season'
   self.assertTrue(self.helper.eligible(direct,folder))
  self.assertTrue(self.helper.eligible(direct,tvshow='JoJo'))
  self.assertFalse(self.helper.eligible(route('movie2=film'),tvshow='stale metadata'))
  self.assertFalse(self.helper.eligible('plugin://other.addon/?mode=16&url=resolver1_episodes=id'))
 def test_ad_callback_is_not_mistaken_for_episode(self):
  self.select_episode();self.lab.path='https://fixture.invalid/ad.mp4';self.monitor()
  self.assertFalse(hasattr(self.mon,'_episode_vast_pending'));self.assertEqual(self.lab.requests,[])
 def test_kodi_original_plugin_path_with_distinct_native_dynpath_is_supported(self):
  item=self.select_episode('animes');item.path=item.getProperty('original_listitem_url')
  self.monitor();self.join()
  self.assertEqual(len(self.lab.requests),1);self.assertEqual(len(self.plays()),1)
  self.assertTrue(self.plays()[0][1].startswith(item.path+'&smarted_vast_resume='))
 def test_plugin_reentry_after_automatic_return_cannot_duplicate(self):
  original=self.select_episode();self.monitor();state=self.join();returned=self.plays()[0][1]
  self.item=self.Item(original.path,returned);self.mon.sessao+=1;self.monitor();self.assertEqual(len(self.lab.requests),1)
  parts=returned.split('?',1)
  with patch.object(sys,'argv',[parts[0],'1','?'+parts[1]]):
   token=self.gate.begin();self.assertEqual(token,state['token']);self.gate.handoff(token,lambda *a:None,1,True,self.item)
  self.assertEqual(len(self.lab.requests),1)
 def test_late_old_selection_cannot_reopen_after_new_manual_episode(self):
  entered=threading.Event();release=threading.Event();download=self.lab.vast.baixar;count=[0]
  def blocking(url):
   count[0]+=1
   if count[0]==1:entered.set();release.wait(3)
   return download(url)
  self.lab.vast.baixar=blocking
  self.select_episode('animes');self.monitor();old=self.mon._episode_vast_pending
  self.assertTrue(entered.wait(2));new=self.select_episode('novelas',2);self.monitor();release.set();old['thread'].join(5);self.join()
  self.assertEqual(len(self.plays()),1);self.assertIs(self.plays()[0][2],new)
 def test_delayed_callback_cannot_claim_over_newer_provider_selection(self):
  self.select_episode();original=self.helper._current;winner=[]
  def superseded():
   state=original()
   if not winner:winner.append(self.gate.begin())
   return state
  self.helper._current=superseded
  self.monitor();self.assertEqual(self.gate.identity(),winner[0])
  self.assertFalse(hasattr(self.mon,'_episode_vast_pending'));self.assertEqual(self.lab.requests,[])
 def test_device_route_lookup_is_outside_non_reentrant_selection_lock(self):
  import contextlib
  held=threading.local();identity=self.gate._identity
  @contextlib.contextmanager
  def checked():
   with identity():
    held.value=True
    try:yield
    finally:held.value=False
  self.gate._identity=checked
  def route_lookup():
   self.assertFalse(getattr(held,'value',False),'device routing would deadlock on nested identity flock')
   return True
  self.lab.mods['smart_ads'].usar_vast=route_lookup
  item=self.select_episode();uri=item.getProperty('original_listitem_url').split('?',1)
  with patch.object(sys,'argv',[uri[0],'1','?'+uri[1]]):
   token=self.gate.begin();self.gate.handoff(token,lambda *a:(setattr(self.lab,'path',item.path),setattr(self.lab,'playing',True)),1,True,item)
  self.assertEqual(item.getProperty(self.helper.OWNER),'')
 def test_monitor_recovery_exception_does_not_escape_or_break_original_monitor(self):
  self.select_episode()
  def broken(monitor):raise ImportError('simulate unavailable recovery dependency')
  self.scope['on_av_started']=broken
  self.monitor();self.assertTrue(self.lab.playing);self.assertEqual(self.lab.requests,[])
 def test_stale_original_origin_does_not_skip_another_episode(self):
  item=self.select_episode('animes');parts=item.getProperty('original_listitem_url').split('?',1)
  with patch.object(sys,'argv',[parts[0],'1','?'+parts[1]]):
   token=self.gate.begin();self.gate.handoff(token,lambda *a:(setattr(self.lab,'path',item.path),setattr(self.lab,'playing',True)),1,True,item)
  self.assertEqual(len(self.lab.requests),1)
  self.select_episode('doramas');self.monitor();self.join()
  self.assertEqual(len(self.lab.requests),2)
 def test_manual_same_episode_after_original_gate_has_normal_opportunity(self):
  item=self.select_episode('animes');parts=item.getProperty('original_listitem_url').split('?',1)
  with patch.object(sys,'argv',[parts[0],'1','?'+parts[1]]):
   token=self.gate.begin();self.gate.handoff(token,lambda *a:(setattr(self.lab,'path',item.path),setattr(self.lab,'playing',True)),1,True,item)
  self.monitor();self.monitor();self.assertEqual(len(self.lab.requests),1)
  self.select_episode('animes');self.monitor();self.join()
  self.assertEqual(len(self.lab.requests),2)
 def test_signed_monitor_has_no_extra_addon_module_dependency(self):
  self.assertIn(p.EMBED_MARKER,SRC['smart_ads.py'])
  for source in (SRC['smart_ads.py'],SRC['selection_vast.py']):
   for node in ast.walk(ast.parse(source)):
    if isinstance(node,ast.Import):self.assertNotIn('episode_vast',[a.name for a in node.names])
    if isinstance(node,ast.ImportFrom):self.assertNotEqual(node.module,'episode_vast')
 def test_original_begin_and_native_resolve_do_not_import_episode_module_or_inspect_item(self):
  import builtins
  original=builtins.__import__;imports=[]
  def checked(name,*a,**kw):
   imports.append(name)
   if name=='episode_vast':raise AssertionError('addon dependency reintroduced')
   return original(name,*a,**kw)
  class OriginalItem:
   def setProperty(self,*a):raise AssertionError('native resolver ListItem modified')
  with patch('builtins.__import__',side_effect=checked):
   token=self.gate.begin();called=[]
   self.gate.handoff(token,lambda *a:called.append(a),1,True,OriginalItem())
  self.assertEqual(len(called),1);self.assertNotIn('episode_vast',imports)
 def test_only_two_small_integration_points_and_original_movie_attempt_unchanged(self):
  if BASE:
   with zipfile.ZipFile(BASE) as z:before={n:z.read(p.PREFIX+n).decode() for n in ('smart_ads.py','selection_vast.py')}
  else:before={n:json.loads(Path('.cache/vod-coverage/inspection.json').read_text())['sources'][p.PREFIX+n] for n in ('smart_ads.py','selection_vast.py')}
  def functions(s):return {n.name:ast.get_source_segment(s,n) for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef)}
  for name,allowed in [('smart_ads.py',{'_talvez_mostrar'}),('selection_vast.py',{'begin'})]:
   a,b=functions(before[name]),functions(SRC[name]);self.assertTrue(a.keys()<=b.keys());self.assertEqual({k for k in a if a[k]!=b[k]},allowed)
  for key in ('handoff','_attempt','install_provider'):
   self.assertEqual(functions(before['selection_vast.py'])[key],functions(SRC['selection_vast.py'])[key])

if __name__=='__main__':
 result=unittest.main(verbosity=2,exit=False).result
 if os.environ.get('EPISODE_CASE_REPORT'):Path(os.environ['EPISODE_CASE_REPORT']).write_text(json.dumps(REPORT,indent=2))
 sys.exit(0 if result.wasSuccessful() else 1)
