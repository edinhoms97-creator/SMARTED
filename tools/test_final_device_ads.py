#!/usr/bin/env python3
"""Controlled/static tests only. No real ad requests or physical-device claims."""
import ast,contextlib,importlib.util,json,os,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_final_device_ads as final

ROOT=Path(__file__).resolve().parent.parent

class Tests(unittest.TestCase):
 def route(self, classifier):
  props={}
  window=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=lambda k,v:props.update({k:v}))
  self.routing_module=types.SimpleNamespace(_identity=contextlib.nullcontext,_window=lambda:window)
  scope={'_variante':types.SimpleNamespace(classificar_dispositivo=classifier),'MOTOR_ADMOB':'admob','MOTOR_VAST':'vast','_SAUDE_ADMOB':{'desativado_ate':99999999999}}
  exec(final.smart('def motor_anuncio(agora=None):\n    pass\n'),scope)
  return scope['motor_anuncio']
 def test_exclusive_dispatch_does_not_fallback_on_mobile_sdk_failure(self):
  for kind,expected in [('mobile','admob'),('android_tv','vast'),('box_stick','vast'),('projetor','vast'),('unknown','vast')]:
   route=self.route(lambda:(kind,'controlled'))
   with patch.dict(sys.modules,{'selection_vast':self.routing_module}):self.assertEqual(route()[0],expected)
 def test_unknown_classifier_failure_never_initializes_admob(self):
  def fail():raise RuntimeError('unavailable')
  route=self.route(fail)
  with patch.dict(sys.modules,{'selection_vast':self.routing_module}):self.assertEqual(route()[0],'vast')
 def test_network_is_fixed_across_interpreters_and_transient_classification(self):
  kinds=iter([('mobile','first'),('box_stick','changed')])
  route=self.route(lambda:next(kinds))
  with patch.dict(sys.modules,{'selection_vast':self.routing_module}):
   self.assertEqual(route()[0],'admob')
   self.assertEqual(route()[0],'admob')
   # The same Kodi Window + file lock are shared across Python interpreters.
   self.assertEqual(next(kinds)[0],'box_stick')
 def ui(self):
  self.props={};self.commands=[];self.waits=[]
  props=self.props
  class Window:
   def __init__(self,*a):pass
   def setProperty(self,key,value):props[key]=value
   def getProperty(self,key):return props.get(key,'')
   def clearProperty(self,key):props.pop(key,None)
  mods={'xbmc':types.SimpleNamespace(executebuiltin=self.commands.append,getCondVisibility=lambda q:True),'xbmcgui':types.SimpleNamespace(Window=Window)}
  spec=importlib.util.spec_from_file_location('tested_vast_ui',ROOT/'android-build/device-final/vast_ui.py');module=importlib.util.module_from_spec(spec)
  with patch.dict(sys.modules,mods):spec.loader.exec_module(module)
  return module
 def test_vod_and_live_hide_only_ad_and_release_before_content(self):
  for route in ('vod','live'):
   ui=self.ui()
   def ad():
    self.assertTrue(self.props.get(ui.PROPERTY));ui.busy_wait(self.waits.append)(.1)
   with ui.without_busy():ad()
   self.assertFalse(self.props.get(ui.PROPERTY));self.assertEqual(self.waits,[.1])
   ui.busy_wait(self.waits.append)(.2)
   self.assertEqual(len(self.commands),4) # two entry closes, two native pump closes
   self.assertTrue(all('Dialog.Close(busy' in c for c in self.commands))
 def test_error_releases_busy_and_stale_session_cannot_clear_new_ad(self):
  ui=self.ui()
  with self.assertRaises(RuntimeError):
   with ui.without_busy():raise RuntimeError('native failure')
  self.assertFalse(self.props.get(ui.PROPERTY))
  with ui.without_busy():self.props[ui.PROPERTY]='new-ad-owner'
  self.assertEqual(self.props[ui.PROPERTY],'new-ad-owner')
 def test_presentation_source_has_no_player_or_tracking(self):
  text=(ROOT/'android-build/device-final/vast_ui.py').read_text()
  for forbidden in ('Player(','.play(','.stop(','.seekTime(','.pause(','.sleep(', 'tracking_send','http','requests'):self.assertNotIn(forbidden,text)
 def test_live_function_only_decorated_and_wait_presentation_wrapped(self):
  src=(ROOT/'.cache/vast-external-only/reference/vast_live.py')
  if src.exists():self.check_live(src.read_text())
  elif os.environ.get('FINAL_BASE_APK'):
   with zipfile.ZipFile(os.environ['FINAL_BASE_APK']) as z:self.check_live(z.read(final.PREFIX+'vast_live.py').decode())
  else:self.skipTest('requires exact APK byte test in CI')
 def check_live(self,before):
  a=ast.parse(before);b=ast.parse(final.live(before))
  b.body=[n for n in b.body if not isinstance(n,ast.ImportFrom) or n.module!='vast_ui']
  node=next(n for n in b.body if isinstance(n,ast.FunctionDef) and n.name=='reproduzir_live');node.decorator_list=[]
  wait=next(n for n in node.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='wait' for t in n.targets));wait.value=wait.value.args[0]
  self.assertEqual(ast.dump(a,include_attributes=False),ast.dump(b,include_attributes=False))
 def test_exact_apk_contracts(self):
  path=os.environ.get('FINAL_BASE_APK')
  if not path:self.skipTest('requires exact production APK in CI')
  with zipfile.ZipFile(path) as z:
   self.assertEqual(final.sha(Path(path).read_bytes()),final.BASE_SHA)
   payload=final.python_payload(z)
   self.check_live(z.read(final.PREFIX+'vast_live.py').decode())
   import xml.etree.ElementTree as ET
   for path in final.BUSY_PATHS:
    before=z.read(path).decode();after=payload[path].decode()
    ET.fromstring(after)
    self.assertIn(final.BUSY_EMPTY,after)
    self.assertIn('start="100" end="0" time="0" condition="!'+final.BUSY_EMPTY+'"',after)
    self.assertEqual(after.replace(' + '+final.BUSY_EMPTY,'').replace('\n\t\t\t<animation effect="fade" start="100" end="0" time="0" condition="!'+final.BUSY_EMPTY+'">Conditional</animation>',''),before)
   src=z.read(final.PREFIX+'smart_ads.py').decode();result=payload[final.PREFIX+'smart_ads.py'].decode()
   # Existing mobile observer/retomada, VIP, return, checkout etc remain exact.
   for name in ('mostrar_preroll','mostrar_abertura','vip_ativo','tocar_anuncio','abrir_anuncio'):
    def fn(s):return ast.dump(next(n for n in ast.parse(s).body if isinstance(n,ast.FunctionDef) and n.name==name),include_attributes=False)
    self.assertEqual(fn(src),fn(result))
   from patch_vast_session_cleanup import manifest_components
   _,records=manifest_components(payload['AndroidManifest.xml'])
   self.assertFalse(records['com.google.android.gms.ads.MobileAdsInitProvider']['enabled_before'])
   for name in ('smartedtv.full.AppOpenActivity','smartedtv.full.PreRollActivity','com.google.android.gms.ads.AdActivity','com.google.android.gms.ads.AdService'):
    self.assertTrue(records[name]['enabled_before'])
   self.assertIn(final.APP_ID,z.read(final.PREFIX+'ads_admob.py').decode())
   self.assertIn(final.OPEN_ID,z.read(final.PREFIX+'ads_admob.py').decode())
   self.assertIn(final.VIDEO_ID,z.read(final.PREFIX+'ads_admob.py').decode())

if __name__=='__main__':unittest.main(verbosity=2)
