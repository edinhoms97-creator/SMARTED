#!/usr/bin/env python3
"""Real original VAST code with controlled native callbacks/media; no production pixels.
Use exact candidate bytes in CI. Local fallback is the inspected production source
plus the exact same presentation/routing transforms, not physical playback proof.
"""
import contextlib,json,os,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
if os.environ.get('FINAL_CANDIDATE_APK'):
 os.environ['SELECTION_BASE_APK']=os.environ['FINAL_CANDIDATE_APK']
from test_selection_flow import Lab
from patch_final_device_ads import PREFIX,live,selection
import patch_vip_stability as vip_guard

class PlaybackTests(unittest.TestCase):
 def setUp(self):
  self.args=patch.object(sys,'argv',['plugin://plugin.video.BrazucaPlay.Matrix','1','?mode=16']);self.args.start()
  # Lab creates a throwaway observer before our candidate UI is installed.
  # Only that bootstrap import gets a no-op presentation decorator. Below,
  # the actual candidate UI + observer are loaded and used for all playback.
  bootstrap_ui=types.SimpleNamespace(without_busy=lambda:lambda function:function,busy_wait=lambda wait:wait)
  previous_ui=sys.modules.get('vast_ui')
  sys.modules['vast_ui']=bootstrap_ui
  try:self.lab=Lab()
  finally:
   if previous_ui is None:sys.modules.pop('vast_ui',None)
   else:sys.modules['vast_ui']=previous_ui
  candidate=os.environ.get('FINAL_CANDIDATE_APK')
  if candidate:
   with zipfile.ZipFile(candidate) as z:self.source={n:z.read(PREFIX+n).decode() for n in ('vast_ui.py','vast_live.py','selection_vast.py')}
  else:
   inspected=json.loads(Path('.cache/device-final/inspection.json').read_text())
   self.source={'vast_ui.py':Path('android-build/device-final/vast_ui.py').read_text(),'vast_live.py':live(Path('.cache/vast-external-only/reference/vast_live.py').read_text()),'selection_vast.py':vip_guard.selection(selection(inspected['selection_vast.py']))}
  self.lab.mods['smart_ads'].usar_vast=lambda:True
  self.lab.mods['xbmcgui'].Window.clearProperty=lambda window,key:self.lab.props.pop(key,None)
  ui=types.ModuleType('vast_ui');exec(compile(self.source['vast_ui.py'],'<candidate-vast-ui>','exec'),ui.__dict__);sys.modules['vast_ui']=ui
  self.ui=ui
  module=types.ModuleType('vast_live');exec(compile(self.source['vast_live.py'],'<candidate-live>','exec'),module.__dict__);sys.modules['vast_live']=module
  gate=types.ModuleType('selection_vast');exec(compile(self.source['selection_vast.py'],'<candidate-selection>','exec'),gate.__dict__);sys.modules['selection_vast']=gate;self.lab.gate=gate
  play=self.lab.play
  def checked_play(url,log=None):
   self.assertTrue(self.lab.props.get(ui.PROPERTY),'busy must be hidden at native ad dispatch')
   return play(url,log)
  self.lab.vast._tocar=checked_play
 def tearDown(self):
  self.lab.close();sys.modules.pop('vast_ui',None);self.args.stop()
 def handoff(self,is_live):
  gate=self.lab.gate;token=gate.begin()
  def native(item):
   self.assertFalse(self.lab.props.get(self.ui.PROPERTY),'normal content loading must be restored before native handoff')
   return item
  item=object();self.assertIs(gate.handoff(token,native,item,_smarted_repeat=is_live),item)
  self.assertFalse(self.lab.props.get(self.ui.PROPERTY))
 def test_vod_and_live_complete_original_tracking_and_ui_release(self):
  for is_live in (False,True):self.handoff(is_live)
  self.assertEqual(len(self.lab.requests),2)
  self.assertEqual(sum(url.endswith('/complete') for url in self.lab.sent),2)
  self.assertEqual(sum(url.endswith('/impression') for url in self.lab.sent),2)
 def test_terminal_skip_error_no_fill_release_next_selection(self):
  for mode in ('skip','player-error','no-start','refused','request-error'):
   self.lab.mode=mode;self.handoff(True)
  self.lab.mode='complete';self.handoff(False)
  self.assertEqual(len(self.lab.requests),6)
 def test_activation_during_pending_vast_prevents_play_and_releases_content(self):
  original=self.lab.vast.baixar
  def activate_while_downloading(url):
   data=original(url)
   self.lab.mods['smart_ads'].vip_ativo=lambda:True
   return data
  self.lab.vast.baixar=activate_while_downloading
  self.handoff(False)
  self.assertEqual(len(self.lab.requests),1)  # Requested before activation.
  self.assertEqual(self.lab.sent,[])
  self.assertFalse(self.lab.playing)
  self.handoff(True)
  self.assertEqual(len(self.lab.requests),1)  # No new request during VIP.
 def test_mobile_delegates_without_vast_or_busy_scope(self):
  self.lab.mods['smart_ads'].usar_vast=lambda:False
  self.handoff(False)
  self.assertEqual(self.lab.requests,[])
  self.assertEqual(self.lab.sent,[])

if __name__=='__main__':unittest.main(verbosity=2)
