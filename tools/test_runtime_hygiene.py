#!/usr/bin/env python3
"""Sandbox filesystem/process simulations; NOT Android or native player tests."""
import hashlib,importlib.util,json,os,subprocess,sys,tempfile,time,unittest,zipfile
from pathlib import Path

SOURCE=Path(__file__).resolve().parent.parent/'android-build/device-final/runtime_hygiene.py'
spec=importlib.util.spec_from_file_location('runtime_hygiene',SOURCE)
h=importlib.util.module_from_spec(spec)
if os.environ.get('FINAL_CANDIDATE_APK'):
 with zipfile.ZipFile(os.environ['FINAL_CANDIDATE_APK']) as z:actual=z.read('assets/addons/service.smarted.bootstrap/runtime_hygiene.py')
 assert actual==SOURCE.read_bytes(), 'Candidate hygiene differs from tested subprocess source'
 exec(compile(actual,'<candidate-runtime-hygiene>','exec'),h.__dict__)
else:spec.loader.exec_module(h)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.profile=self.root/'profile';self.profile.mkdir();self.temp=self.root/'temp';self.temp.mkdir()
  self.cache=self.temp/'archive_cache';self.cache.mkdir()
  protected=('addon_data/service.smarted.bootstrap/vip.json','addon_data/service.smarted.bootstrap/vip.json.tmp','addon_data/service.smarted.bootstrap/device-cookie.txt','addon_data/service.smarted.bootstrap/ads-regra.json','addon_data/plugin.video.BrazucaPlay.Matrix/settings.xml','Database/MyVideos131.db','Thumbnails/art.jpg','favourites.xml','guisettings.xml','advancedsettings.xml','history.xml','sources.xml')
  self.saved={}
  for name in protected:
   p=self.profile/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(('persistent:'+name).encode());self.saved[p]=p.read_bytes()
 def intact(self):
  for path,data in self.saved.items():self.assertEqual(path.read_bytes(),data,str(path))
 def stale(self,name='0123abcd.fi',data=b'cache',age=8*86400):
  f=self.cache/name;f.write_bytes(data);os.utime(f,(time.time()-age,)*2);return f
 def session(self):return h.Session(str(self.profile),str(self.temp))
 def test_normal_open_close_repeated_preserves_every_persistent_byte(self):
  for _ in range(10):
   old=self.stale();s=self.session();self.assertTrue(s.start());self.assertFalse(old.exists());s.finish(True)
   self.assertEqual(json.loads((self.profile/'smarted-runtime/session.json').read_text())['phase'],'clean');self.intact()
 def test_new_process_reopen_retains_profile_and_warm_cache(self):
  warm=self.stale(age=1)
  for _ in range(3):
   code=f"import sys;sys.path.insert(0,{str(SOURCE.parent)!r});from runtime_hygiene import Session;s=Session({str(self.profile)!r},{str(self.temp)!r});assert s.start();s.finish(True)"
   subprocess.run([sys.executable,'-c',code],check=True,timeout=5)
  self.assertTrue(warm.exists());self.intact()
 def test_killed_process_recovers_on_next_start(self):
  code=f"import sys,os;sys.path.insert(0,{str(SOURCE.parent)!r});from runtime_hygiene import Session;s=Session({str(self.profile)!r},{str(self.temp)!r});s.start();os._exit(9)"
  self.assertEqual(subprocess.run([sys.executable,'-c',code],timeout=5).returncode,9)
  self.stale();s=self.session();self.assertTrue(s.start());self.assertTrue(s.value['previous_shutdown_unobserved']);s.finish(True);self.intact()
 def test_exceptions_keep_dirty_marker_not_false_success(self):
  class Monitor:
   def abortRequested(self):return False
  def fail(m):raise RuntimeError('simulated failure')
  with self.assertRaises(RuntimeError):h.run(fail,Monitor(),str(self.profile),str(self.temp),lambda s:None)
  s=self.session();s.start();self.assertTrue(s.value['previous_shutdown_unobserved']);s.finish(True);self.intact()
 def test_no_recursive_or_broad_suffix_deletion(self):
  for name in ['unknown.fi','0123abcd.db','settings.xml','kodi.log','temp.tmp','video.part','0123abcd.fi.bak']:
   self.stale(name)
  nested=self.cache/'nested';nested.mkdir();(nested/'0123abcd.fi').write_text('keep')
  report=h.clean_cache(str(self.temp));self.assertEqual(report['removed'],0);self.intact()
 def test_symlink_hardlink_and_parent_symlink_rejected(self):
  target=next(iter(self.saved));(self.cache/'0123abcd.fi').symlink_to(target)
  os.link(target,self.cache/'1111abcd.fi');h.clean_cache(str(self.temp));self.intact()
  alias=self.root/'alias';alias.symlink_to(self.temp,target_is_directory=True)
  self.stale('2222abcd.fi');self.assertTrue(h.clean_cache(str(alias))['skipped']);self.assertTrue((self.cache/'2222abcd.fi').exists())
 def test_empty_old_cache_removed_fresh_or_nonempty_warm_retained(self):
  stale=self.stale(data=b'',age=600);fresh=self.stale('2222abcd.fi',data=b'',age=1);warm=self.stale('3333abcd.fi',age=60)
  h.clean_cache(str(self.temp));self.assertFalse(stale.exists());self.assertTrue(fresh.exists());self.assertTrue(warm.exists());self.intact()
 def test_duplicate_bootstrap_does_not_start_or_clean_twice(self):
  a,b=self.session(),self.session();self.assertTrue(a.start());self.assertFalse(b.start());a.finish(True);self.intact()
 def test_bounds_missing_and_unresolved_paths(self):
  for i in range(h.MAX_ENTRIES+20):self.stale('%08x.fi'%i)
  r=h.clean_cache(str(self.temp));self.assertLessEqual(r['examined'],h.MAX_ENTRIES);self.assertTrue(r['bounded'])
  self.assertTrue(h.clean_cache('special://temp')['skipped']);self.assertTrue(h.clean_cache(str(self.root/'missing'))['skipped']);self.intact()
 def test_early_background_return_keeps_service_alive_until_abort(self):
  class Monitor:
   waits=0
   def abortRequested(self):return self.waits>=3
   def waitForAbort(self,seconds):self.waits+=1;return self.abortRequested()
  m=Monitor();h.run(lambda monitor:None,m,str(self.profile),str(self.temp),lambda s:None)
  self.assertEqual(m.waits,3);self.assertEqual(json.loads((self.profile/'smarted-runtime/session.json').read_text())['phase'],'clean');self.intact()

if __name__=='__main__':unittest.main(verbosity=2)
