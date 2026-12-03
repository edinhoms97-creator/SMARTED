#!/usr/bin/env python3
"""Provider-policy restoration only. No real ads, SDK init or device tests."""
import ast,contextlib,json,os,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_restore_mobile_admob as p
if os.environ.get('RESTORE_CANDIDATE_APK'):os.environ['ALL_VAST_CANDIDATE_APK']=os.environ['RESTORE_CANDIDATE_APK']
import test_vast_all_android as regression
from test_final_device_mapping import cases,evaluate
from patch_final_device_ads import variant
SRC=regression.SRC
if not os.environ.get('RESTORE_CANDIDATE_APK'):SRC['smart_ads.py']=p.python_source('smart_ads.py',SRC['smart_ads.py'])
ROWS=[]

class Tests(unittest.TestCase):
 def source(self,name):
  apk=os.environ.get('RESTORE_CANDIDATE_APK')
  if apk:
   with zipfile.ZipFile(apk) as z:return z.read(p.PREFIX+name).decode()
  if name=='variante.py':return variant(json.loads(Path('.cache/device-final/inspection.json').read_text())['variante.py'])
  if name=='ads_admob.py':return Path('.cache/device-final/ads_admob.py').read_text().replace('ENABLED = False','ENABLED = True')
  return SRC[name]
 def route(self,kind,props=None):
  props={} if props is None else props
  gate=types.SimpleNamespace(_identity=contextlib.nullcontext,_window=lambda:types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=lambda k,v:props.update({k:v})))
  classifier=types.SimpleNamespace(classificar_dispositivo=lambda:(kind,'fixture'))
  scope={'MOTOR_ADMOB':'admob','MOTOR_VAST':'vast','_variante':classifier}
  fn=regression.function(SRC['smart_ads.py'],'motor_anuncio',scope)
  return lambda:self.call(fn,gate),classifier,props
 def call(self,fn,gate):
  with patch.dict(sys.modules,{'selection_vast':gate}):return fn()
 def test_actual_restored_policy_matches_original_exactly(self):
  n=next(n for n in ast.parse(SRC['smart_ads.py']).body if isinstance(n,ast.FunctionDef) and n.name=='motor_anuncio')
  self.assertEqual(ast.get_source_segment(SRC['smart_ads.py'],n),p.ORIGINAL_POLICY)
 def test_actual_unchanged_hardware_classifier_17_required_routes(self):
  for case in cases():
   row=evaluate(self.source('variante.py'),SRC['smart_ads.py'],case)
   self.assertEqual(row['selected_network'],case['expected_network'],case)
   ROWS.append({'case':case['case'],'device_fixture':case['category'],'selected_network':row['selected_network'],'expected':case['expected_network'],'physical_test':False,'real_sdk_requests':None})
 def test_tablet_rom_box_touch_tv_and_conventional_tablet(self):
  source=self.source('variante.py')
  case={'model':'Tablet','characteristics':'tablet','television':False}
  self.assertEqual(evaluate(source,SRC['smart_ads.py'],case,generic_hardware='Amlogic S905X4')['selected_network'],'VAST')
  self.assertEqual(evaluate(source,SRC['smart_ads.py'],case)['selected_network'],'AdMob')
 def test_original_cached_network_remains_fixed_without_fallback(self):
  route,classifier,props=self.route('mobile');self.assertEqual(route()[0],'admob')
  classifier.classificar_dispositivo=lambda:('box_stick','transient')
  self.assertEqual(route()[0],'admob')
  route,_,_=self.route('mobile',{'smarted.ads.device.engine':'vast'});self.assertEqual(route()[0],'vast')
 def test_unknown_or_failed_classification_remains_vast(self):
  route,c,_=self.route('unknown');self.assertEqual(route()[0],'vast')
  route,c,_=self.route('mobile')
  def fail():raise RuntimeError('fixture')
  c.classificar_dispositivo=fail;self.assertEqual(route()[0],'vast')
 def test_mobile_entry_restores_admob_tv_keeps_vast_and_vip_blocks_both(self):
  for kind,expected in (('mobile','admob'),('android_tv','vast'),('box_stick','vast'),('projetor','vast')):
   route,_,_=self.route(kind);commands=[];vast=[]
   scope={'vip_ativo':lambda:False,'android':lambda:True,'perfil_dispositivo':lambda:('fixture','fixture'),'motor_anuncio':route,'MOTOR_VAST':'vast','ATIVIDADE_ABERTURA':'open','tocar_anuncio_de_video':lambda log:vast.append(True) or True,'builtin_para':lambda activity,**kw:'admob:'+activity,'xbmc':types.SimpleNamespace(executebuiltin=commands.append),'_PROVEDOR_LOGCAT':None,'os':types.SimpleNamespace(path=types.SimpleNamespace(isfile=lambda p:False)),'_LOGCAT_BIN':'fixture'}
   entry=regression.function(SRC['smart_ads.py'],'tocar_anuncio',scope)
   self.assertTrue(entry('preroll'));self.assertEqual(len(commands),int(expected=='admob'));self.assertEqual(len(vast),int(expected=='vast'))
   commands.clear();vast.clear();self.assertEqual(entry('open'),expected=='admob')
   scope['vip_ativo']=lambda:True;commands.clear();vast.clear();self.assertFalse(entry('preroll'));self.assertFalse(entry('open'));self.assertEqual(commands+vast,[])
 def test_admob_enabled_without_any_id_or_configuration_change(self):
  scope={};exec(self.source('ads_admob.py'),scope);self.assertTrue(scope['enabled']())
  self.assertEqual(scope['APP_ID'],'ca-app-pub-2066014755407744~5076693043')
  self.assertEqual(scope['APP_OPEN_ID'],'ca-app-pub-2066014755407744/4214378379')
  self.assertEqual(scope['VIDEO_ID'],'ca-app-pub-2066014755407744/3572039686')
 def test_mobile_explicit_gate_defers_to_existing_admob_monitor_no_vast(self):
  c=regression.fixture.EpisodeTests('test_series_episode');c.setUp()
  try:
   route,_,_=self.route('mobile');use=lambda:route()[0]=='vast'
   c.lab.mods['smart_ads'].usar_vast=use;c.scope['usar_vast']=use
   token=c.gate.begin();native=[];c.gate.handoff(token,lambda *a:native.append(True))
   self.assertEqual(native,[True]);self.assertEqual(c.lab.requests,[])
  finally:c.doCleanups()

if __name__=='__main__':
 suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
 # Replay unchanged VAST ownership/return tests with TV routing fixtures.
 names=('test_regression_old_episode_callback_after_new_movie_begin_keeps_new_identity','test_required_transitions_series_anime_movie_live_channel_and_same_route','test_unowned_callback_cannot_create_or_overwrite_selection','test_new_selection_created_during_old_callback_is_preserved','test_manual_new_episode_same_or_other_category_always_gets_own_opportunity','test_automatic_plugin_return_preserves_token_without_duplicate','test_vip_activation_during_request_stops_ad_and_releases_selected_content')
 suite.addTests(regression.Tests(name) for name in names)
 result=unittest.TextTestRunner(verbosity=2).run(suite)
 if os.environ.get('RESTORE_CASE_REPORT'):Path(os.environ['RESTORE_CASE_REPORT']).write_text(json.dumps(ROWS,ensure_ascii=False,indent=2))
 sys.exit(0 if result.wasSuccessful() else 1)
