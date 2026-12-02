#!/usr/bin/env python3
"""Exact candidate gate/engine with simulated Kodi/network; never production pixels."""
import ast,json,os,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_vast_all_android as p

if os.environ.get('ALL_VAST_CANDIDATE_APK'):
 os.environ['EPISODE_CANDIDATE_APK']=os.environ['ALL_VAST_CANDIDATE_APK']
 os.environ['SELECTION_BASE_APK']=os.environ['ALL_VAST_CANDIDATE_APK']
import test_episode_vast as fixture
if not os.environ.get('ALL_VAST_CANDIDATE_APK'):
 fixture.SRC={**fixture.SRC,**{n:p.python_source(n,fixture.SRC[n]) for n in ('smart_ads.py','selection_vast.py')}}
 fixture.SRC['episode_vast.py']=fixture.SRC['smart_ads.py'].split(fixture.p.EMBED_MARKER,1)[1]
 # Local fallback must use the same verified observer as the published base.
 import test_selection_flow as engine_fixture
 from patch_final_device_ads import live
 engine_fixture.SOURCES[p.PREFIX+'vast_live.py']={'source':live(Path('.cache/vast-external-only/reference/vast_live.py').read_text())}
SRC=fixture.SRC
DEVICES=('android-tv','tv-box','tv-stick','projetor','celular','tablet')
CATEGORIES=('filmes','series','animes','desenhos','doramas','novelas','live')
VALUES={'filmes':'movie2=film','live':'chresolver1=channel',**fixture.CASES}
MATRIX=[]
TERMINALS=[]

def function(source,name,scope):
 node=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.FunctionDef) and n.name==name)
 exec(compile(ast.Module(body=[node],type_ignores=[]),'<candidate-function>','exec'),scope)
 return scope[name]

class Tests(unittest.TestCase):
 def setUp(self):
  self.c=fixture.EpisodeTests('test_series_episode');self.c.setUp();self.addCleanup(self.c.doCleanups)
  c=self.c
  self.policy=function(SRC['smart_ads.py'],'motor_anuncio',{'MOTOR_VAST':'vast','MOTOR_ADMOB':'admob','_variante':None})
  self.use=function(SRC['smart_ads.py'],'usar_vast',{'motor_anuncio':self.policy,'MOTOR_VAST':'vast'})
  c.lab.mods['smart_ads'].usar_vast=self.use;c.scope['usar_vast']=self.use
 def item(self,category):
  c=self.c;c.mon.sessao+=1
  item=c.Item('https://content.invalid/'+category+'.m3u8',fixture.route(VALUES[category]))
  c.item=item;c.lab.path=item.path;c.lab.playing=True
  return item
 def begin(self,item):
  head,query=item.getProperty('original_listitem_url').split('?',1)
  with patch.object(sys,'argv',[head,'1','?'+query]):return self.c.gate.begin()
 def resolve(self,category):
  c=self.c;item=self.item(category);token=self.begin(item)
  def native(*args):
   c.lab.path=item.path;c.lab.playing=True
   return item
  self.assertIs(c.gate.handoff(token,native,1,True,item,_smarted_repeat=category=='live'),item)
  return token,item
 def test_policy_all_android_ignores_cached_admob_and_classifier_without_modifying_it(self):
  for device in DEVICES:
   with self.subTest(device=device):
    self.c.lab.props['smarted.ads.device.engine']='admob'
    self.assertTrue(self.use());self.assertEqual(self.policy()[0],'vast')
 def test_category_device_matrix_real_gate_mock_network_and_native_callbacks(self):
  c=self.c
  for device in DEVICES:
   for category in CATEGORIES:
    with self.subTest(device=device,category=category):
     count=len(c.lab.requests);pixels=len(c.lab.sent);events=len(c.events)
     token,item=self.resolve(category);c.monitor();c.monitor()
     sent=c.lab.sent[pixels:];ev=c.events[events:]
     self.assertEqual(len(c.lab.requests)-count,1)
     self.assertTrue(c.gate.current(token));self.assertTrue(c.lab.playing)
     self.assertEqual(c.lab.path,item.path);self.assertEqual(item.getProperty(c.helper.OWNER),token)
     self.assertIn('onAVStarted',ev);self.assertIn('onPlayBackEnded',ev)
     self.assertTrue(any(u.endswith('/impression') for u in sent));self.assertTrue(any(u.endswith('/complete') for u in sent))
     MATRIX.append({'device':device,'category':category,'mode':'controlled, no real network/player','vast_request_calls_mock':1,'http_status_real':None,'http_response_ms_real':None,'response_fixture':'InLine','no_fill_mock':False,'ad_native_started_mock':True,'impression_tracking_emitted_mock':True,'impressions_confirmed_provider':None,'complete_tracking_emitted_mock':True,'complete_received_provider':None,'playback_failures_mock':0,'content_return_mock':True,'duplicate_requests_mock':0})
 def test_regression_old_episode_callback_after_new_movie_begin_keeps_new_identity(self):
  self.transition('animes','filmes')
 def transition(self,old,new):
  c=self.c;oldtoken,item=self.resolve(old);c.monitor()
  newitem=c.Item('https://content.invalid/new-'+new+'.m3u8',fixture.route(VALUES[new]));token=self.begin(newitem)
  before=len(c.lab.requests);c.item=item;c.lab.path=item.path;c.lab.playing=True
  c.monitor()
  pending=getattr(c.mon,'_episode_vast_pending',None)
  if pending and pending.get('thread'):pending['thread'].join(5)
  self.assertTrue(c.gate.current(token));self.assertEqual(len(c.lab.requests),before)
  called=[]
  c.gate.handoff(token,lambda *args:called.append(newitem),1,True,newitem,_smarted_repeat=new=='live')
  self.assertEqual(called,[newitem]);self.assertTrue(c.gate.current(token));self.assertEqual(len(c.lab.requests),before+1)
 def test_required_transitions_series_anime_movie_live_channel_and_same_route(self):
  for old,new in (('series','filmes'),('animes','filmes'),('filmes','animes'),('live','filmes'),('live','live'),('animes','animes')):
   with self.subTest(old=old,new=new):self.transition(old,new)
 def test_unowned_callback_cannot_create_or_overwrite_selection(self):
  c=self.c;self.item('animes');before=c.gate.identity();c.monitor()
  self.assertEqual(c.gate.identity(),before);self.assertEqual(c.lab.requests,[]);self.assertTrue(c.lab.playing)
  self.resolve('animes');self.assertEqual(len(c.lab.requests),1)  # explicit new resolver is not blocked
 def test_new_selection_created_during_old_callback_is_preserved(self):
  c=self.c;self.resolve('animes');current=c.helper._current;winner=[]
  def delayed():
   state=current()
   if not winner:winner.append(c.gate.begin())
   return state
  c.helper._current=delayed;c.monitor();self.assertTrue(c.gate.current(winner[0]));self.assertEqual(len(c.lab.requests),1)
 def test_manual_new_episode_same_or_other_category_always_gets_own_opportunity(self):
  c=self.c;tokens=[]
  for category in ('animes','animes','series','doramas','novelas'):
   token,item=self.resolve(category);tokens.append(token);c.monitor()
  self.assertEqual(len(set(tokens)),5);self.assertEqual(len(c.lab.requests),5)
 def test_automatic_plugin_return_preserves_token_without_duplicate(self):
  c=self.c;token,item=self.resolve('animes');returned=c.gate.resume_route(item.getProperty('original_listitem_url'))
  head,query=returned.split('?',1)
  with patch.object(sys,'argv',[head,'1','?'+query]):self.assertEqual(c.gate.begin(),token)
  c.gate.handoff(token,lambda *args:None,1,True,item);c.monitor()
  self.assertEqual(len(c.lab.requests),1);self.assertTrue(c.gate.current(token))
 def test_vip_zero_ads_all_categories_and_devices_with_late_callbacks(self):
  c=self.c;c.vip=True
  for device in DEVICES:
   for category in CATEGORIES:
    token,item=self.resolve(category);c.monitor();self.assertTrue(c.gate.current(token));self.assertTrue(c.lab.playing)
  self.assertEqual(c.lab.requests,[]);self.assertEqual(c.lab.sent,[])
 def test_vip_activation_during_request_stops_ad_and_releases_selected_content(self):
  c=self.c;download=c.lab.vast.baixar
  def activate(url):
   data=download(url);c.vip=True;return data
  c.lab.vast.baixar=activate
  self.resolve('animes');self.assertEqual(len(c.lab.requests),1);self.assertEqual(c.lab.sent,[]);self.assertTrue(c.lab.playing)
 def test_no_fill_or_error_cannot_fallback_to_admob_or_invent_complete(self):
  c=self.c
  for mode in ('empty','request-error','refused','no-start','player-error','timeout','skip'):
   with self.subTest(mode=mode):
    olddoc=c.lab.doc;c.lab.sent.clear();count=len(c.lab.requests);event_count=len(c.events);c.lab.mode='complete' if mode=='empty' else mode
    if mode=='empty':c.lab.doc='<VAST version="3.0"/>'
    token,item=self.resolve('filmes');c.monitor()
    self.assertTrue(c.lab.playing);self.assertTrue(c.gate.current(token));self.assertFalse(any(u.endswith('/complete') for u in c.lab.sent))
    TERMINALS.append({'device':'all-android-policy','category':'filmes','fixture':mode,'vast_request_calls_mock':len(c.lab.requests)-count,'http_status_real':None,'http_response_ms_real':None,'no_fill_mock':mode=='empty','ad_native_started_mock':'onAVStarted' in c.events[event_count:],'impression_tracking_emitted_mock':any(u.endswith('/impression') for u in c.lab.sent),'impressions_confirmed_provider':None,'complete_tracking_emitted_mock':any(u.endswith('/complete') for u in c.lab.sent),'complete_received_provider':None,'playback_failure_fixture':mode in ('refused','no-start','player-error','timeout'),'content_return_mock':True})
    c.lab.doc=olddoc
  c.lab.mode='complete';self.resolve('filmes');self.assertTrue(any(u.endswith('/complete') for u in c.lab.sent))
 def test_opening_and_direct_preroll_policy_never_launch_android_admob_activity(self):
  calls=[]
  scope={'vip_ativo':lambda:False,'android':lambda:True,'perfil_dispositivo':lambda:('celular','fixture'),'motor_anuncio':self.policy,'MOTOR_VAST':'vast','ATIVIDADE_ABERTURA':'open','tocar_anuncio_de_video':lambda log:calls.append('vast') or False}
  entry=function(SRC['smart_ads.py'],'tocar_anuncio',scope)
  self.assertFalse(entry('open'));self.assertEqual(calls,[])
  self.assertFalse(entry('preroll'));self.assertEqual(calls,['vast'])
  # No exec builtin/AdMob names in scope: a fallback would fail this test.
 def test_thirty_five_explicit_selections_no_local_count_cutoff(self):
  for i in range(35):self.resolve(CATEGORIES[i%7]);self.c.monitor()
  self.assertEqual(len(self.c.lab.requests),35)
 def test_callbacks_have_no_identity_creation_or_recovery_worker(self):
  node=next(n for n in ast.walk(ast.parse(SRC['smart_ads.py'])) if isinstance(n,ast.FunctionDef) and n.name=='on_av_started')
  calls={ast.unparse(n.func) for n in ast.walk(node) if isinstance(n,ast.Call)}
  self.assertFalse({'_run','gate.begin','uuid.uuid4','gate._window().setProperty'} & calls)
 def test_admob_flag_is_off_ids_and_code_are_preserved(self):
  candidate=os.environ.get('ALL_VAST_CANDIDATE_APK')
  if candidate:
   with zipfile.ZipFile(candidate) as z:source=z.read(p.PREFIX+'ads_admob.py').decode()
  else:source=p.python_source('ads_admob.py',Path('.cache/device-final/ads_admob.py').read_text().replace('ENABLED = False','ENABLED = True'))
  scope={};exec(source,scope);self.assertFalse(scope['enabled']())
  for name in ('APP_ID','APP_OPEN_ID','VIDEO_ID'):self.assertTrue(scope[name].startswith('ca-app-pub-2066014755407744'))

if __name__=='__main__':
 result=unittest.main(verbosity=2,exit=False).result
 if os.environ.get('ALL_VAST_CASE_REPORT'):
  out=Path(os.environ['ALL_VAST_CASE_REPORT']);out.write_text(json.dumps(MATRIX,indent=2));out.with_name('terminal-cases.json').write_text(json.dumps(TERMINALS,indent=2))
 sys.exit(0 if result.wasSuccessful() else 1)
