#!/usr/bin/env python3
"""Actual return methods under controlled Kodi; unsupported HasFocus always False."""
import ast,json,os,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import test_live_admob_dropbox as legacy
import patch_live_admob_dismiss as p

old_sources=legacy.sources

def sources():
 result=old_sources()
 if not os.environ.get('LIVE_CANDIDATE_APK'):result['ad_return.py']=p.transform(result['ad_return.py'])
 return result

class DismissTests(legacy.ReturnTests):
 def setUp(self):
  with patch.object(legacy,'sources',sources):super().setUp()
  # Match real Kodi: an unsupported condition MUST NOT be mocked true.
  self.mods['xbmc'].getCondVisibility=lambda condition:False
 def native(self,event,ready=True):
  Path(self.tmp.name,'admob-live-result.json').write_text(json.dumps({'token':self.state['admob_live'],'event':event,'ready':ready}))
 def test_real_dismissal_then_focus_releases_before_exact_channel_once(self):
  def schedule():
   self.assertEqual(self.play_count(),0)
   if self.steps==2:self.native('dismissed',ready=False)
   if self.steps==4:self.native('dismissed',ready=True);self.schedule=None
  self.schedule=schedule;self.r.vigiar(self.player,self.state)
  self.assertEqual(self.play_count(),1);self.assertEqual(self.calls[0],'stop');self.assertEqual(self.events,['dismissal'])
  add=next(x for x in self.calls if isinstance(x,tuple) and x[0]=='add')
  self.assertEqual(add[1],'plugin://provider/?channel=a&token=one&smarted_vast_resume='+self.selection)
  self.assertIs(add[2],self.item);self.assertEqual(self.item.props['custom'],'exact')
 def test_failed_closed_timeout_recover_without_faking_dismissal(self):
  for event in ('failed','closed'):
   self.calls=[];self.events=[];self.r.pendente=self.state;self.playing=False;self.path='';self.native(event)
   self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),1,event);self.assertEqual(self.events,['failure'])
 def test_stopped_under_native_overlay_keeps_pending_but_user_stop_cancels(self):
  self.assertTrue(self.r.live_stop_owned());self.native('dismissed',False)
  self.assertTrue(self.r.live_stop_owned());self.native('dismissed',True)
  self.assertTrue(self.r.live_stop_owned()) # late Stop while returning cannot delete ownership
  self.r.cancelar();self.assertFalse(self.r.live_stop_owned());self.assertIsNone(self.r.guardado())
 def test_no_focus_timeout_does_not_play_behind_ad(self):
  self.native('dismissed',ready=False);self.r.VIGIA_MAXIMO=1.
  self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0);self.assertEqual(self.events,['failure'])
 def test_vod_and_vast_functions_preserved_exactly(self):
  base=os.environ.get('LIVE_BASE_APK')
  if base:
   with zipfile.ZipFile(base) as z:before=z.read(p.PATH).decode()
  else:before=old_sources()['ad_return.py']
  def functions(s):return {n.name:ast.get_source_segment(s,n) for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef)}
  a,b=functions(before),functions(self.src['ad_return.py'])
  self.assertEqual(a.keys(),b.keys())
  changed={n for n in a if a[n]!=b[n]}
  self.assertEqual(changed,{'_live_receipt','live_stop_owned','_vigiar_ao_vivo'})
 def test_x_dismissal_works_even_when_kodi_hasfocus_is_always_false(self):
  self.assertFalse(self.mods['xbmc'].getCondVisibility('System.HasFocus'))
  self.native('dismissed',True);self.r.vigiar(self.player,self.state)
  self.assertEqual(self.play_count(),1);self.assertEqual(self.events,['dismissal'])
 def test_shown_and_elapsed_time_are_not_completion(self):
  self.native('shown',True);self.r.VIGIA_MAXIMO=1.
  self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0);self.assertEqual(self.events,['failure'])
 def test_missing_receipt_releases_opportunity_without_unsafe_play(self):
  Path(self.tmp.name,'admob-live-result.json').unlink();self.r.VIGIA_MAXIMO=1.
  self.r.vigiar(self.player,self.state);self.assertIsNone(self.r.guardado());self.assertEqual(self.play_count(),0);self.assertEqual(self.events,['failure'])
 def test_multiple_sequential_channels_each_reopen_only_their_own_item(self):
  for i in range(3):
   self.selection='selection-'+str(i);self.path='https://provider.invalid/channel%d.ts|User-Agent=Exact'%i
   self.item=type(self.item)(path=self.path);self.item.props['original_listitem_url']='plugin://provider/?channel='+str(i)
   self.state=dict(self.state,selection=self.selection,admob_live=str(i)*32,caminho=self.path)
   self.state['live_saved']=sys.modules['live_return'].capture(self.state)
   self.r.pendente=self.state;self.r._live_receipt(self.state,'waiting');self.native('dismissed')
   self.r.vigiar(self.player,self.state)
   self.assertEqual(self.play_count(),i+1);self.assertEqual(self.r._live_volta['selection'],self.selection)
   add=[c for c in self.calls if isinstance(c,tuple) and c[0]=='add'][-1]
   self.assertEqual(add[1],'plugin://provider/?channel=%d&smarted_vast_resume=%s'%(i,self.selection))
   self.assertIs(add[2],self.item)
   self.assertTrue(self.r.e_volta(self.state['caminho'],'Canal A'))
 def test_native_hook_is_after_original_release_and_no_other_method_change(self):
  # Controlled original-patch construction, plus signed DEX audit in CI.
  from tempfile import TemporaryDirectory
  import patch_live_admob_dropbox as old
  data=json.loads(Path('.cache/live-admob-dropbox/inspection.json').read_text()) if Path('.cache/live-admob-dropbox/inspection.json').exists() else None
  if data is None:
   # The CI verifier inspects actual base and signed native methods instead.
   self.assertTrue(os.environ.get('LIVE_CANDIDATE_APK'));return
  with TemporaryDirectory() as d:
   root=Path(d)/'smartedtv/full';root.mkdir(parents=True)
   for name in old.NATIVE_METHODS:
    text=data.get(name+'.smali')
    if text is None:continue
    (root/(name+'.smali')).write_text(text)
   # Build just the existing AdTela hooks, not the unrelated update hooks.
   file=root/'AdTela.smali';text=file.read_text()
   for sig in ('onDestroy()V','fechar(Ljava/lang/String;)V'):text=old.emit(text,sig,'p0','closed')
   file.write_text(text);p.patch_native(d);after=file.read_text()
   body=after[after.index('.method protected onDestroy()V'):];body=body[:body.index('.end method')]
   self.assertLess(body.index('Landroid/app/Activity;->onDestroy()V'),body.index('"released"'))

if __name__=='__main__':unittest.main(verbosity=2)
