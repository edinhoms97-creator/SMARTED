#!/usr/bin/env python3
"""Controlled regression of native manifest parsing and real-byte VAST migration.

These are installation tests, NOT evidence that a simulated catalog works.
The CI Android directory diagnostic separately reads the real addon.
"""
import io,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_home_seed_delivery as seed

class ManifestTests(unittest.TestCase):
 def archive(self,relative='addons/example.py',content=b'original',actual=None):
  manifest=(seed.sha(content)+'\t'+str(len(content))+'\t'+relative+'\n').encode()
  data=io.BytesIO()
  with zipfile.ZipFile(data,'w') as z:
   z.writestr(seed.MANIFEST,manifest);z.writestr(seed.PREFIX+relative,content if actual is None else actual)
  data.seek(0)
  return manifest,zipfile.ZipFile(data)
 def test_exact_bytes_pass(self):
  manifest,z=self.archive()
  with z,patch.object(seed,'MANIFEST_SHA',seed.sha(manifest)):self.assertEqual(seed.seed_audit(z)['mismatches'],[])
 def test_same_length_wrong_hash_is_rejected(self):
  manifest,z=self.archive(actual=b'modified')
  with z,patch.object(seed,'MANIFEST_SHA',seed.sha(manifest)):self.assertEqual(len(seed.seed_audit(z)['mismatches']),1)
 def test_wrong_length_is_rejected(self):
  manifest,z=self.archive(actual=b'new')
  with z,patch.object(seed,'MANIFEST_SHA',seed.sha(manifest)):self.assertEqual(len(seed.seed_audit(z)['mismatches']),1)
 def test_native_manifest_pin_is_not_bypassed(self):
  _,z=self.archive()
  with z,self.assertRaises(ValueError):seed.seed_audit(z)
 def test_unsafe_path_is_rejected(self):
  manifest,z=self.archive(relative='../settings.xml')
  with z,patch.object(seed,'MANIFEST_SHA',seed.sha(manifest)),self.assertRaises(ValueError):seed.seed_audit(z)


def real_migration():
 from test_selection_flow import Lab
 from patch_selection_flow import PREFIX,ENTRY,PACKAGE,MEMBER
 current,candidate=os.environ['HOME_CURRENT_APK'],os.environ['HOME_CANDIDATE_APK']
 lab=Lab()
 try:
  with zipfile.ZipFile(current) as before,zipfile.ZipFile(candidate) as after:
   root=Path(lab.tmp.name)/'bootstrap';root.mkdir()
   for name in ('selection_vast.py','selection-providers.zip','selection-providers.json'):
    if name=='selection_vast.py':assert before.read(PREFIX+name)==after.read(PREFIX+name)
    (root/name).write_bytes(after.read(PREFIX+name))
   gate=lab.gate;gate.__file__=str(root/'selection_vast.py')
   target=Path(lab.mods['xbmcvfs'].translatePath('special://home/addons/plugin.video.BrazucaPlay.Matrix/default.py'));target.parent.mkdir(parents=True)
   target.write_bytes(after.read(ENTRY));gate.install_provider()
   migrated=target.read_bytes()
   assert seed.unpack(migrated.decode())[0]==seed.persist_update(seed.unpack(before.read(ENTRY).decode())[0])
   gate.install_provider();assert target.read_bytes()==migrated
   with zipfile.ZipFile(io.BytesIO(after.read(PACKAGE))) as raw,zipfile.ZipFile(io.BytesIO(before.read(PACKAGE))) as hooked:
    target.write_bytes(raw.read(MEMBER));gate.install_provider()
    assert seed.unpack(target.read_text())[0]==seed.persist_update(seed.unpack(hooked.read(MEMBER).decode())[0])
   # Original updater's actual SaveToFolder receives the real observed update.
   import ast,json
   source=seed.unpack(migrated.decode())[0]
   fn=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='SaveToFolder')
   ns={'os':os,'home':str(target.parent)}
   exec(ast.get_source_segment(source,fn),ns)
   upstream=Path(os.environ['HOME_UPSTREAM_PROVIDER']).read_bytes();assert seed.sha(upstream)==seed.UPSTREAM_SHA
   ns['SaveToFolder'](str(target.parent),'default.py',upstream)
   manifest=json.loads(after.read(PREFIX+'selection-providers.json'))
   assert seed.sha(target.read_bytes())==manifest[seed.UPSTREAM_SHA]
   upstream_migrated=seed.unpack(target.read_text())[0]
   assert upstream_migrated==seed.persist_update(seed.provider(seed.unpack(upstream.decode())[0])[0])
   # No catalog/update code except SaveToFolder, and only same nine VAST handoffs.
   ns['SaveToFolder'](str(target.parent),'default.py',b'user modified provider')
   assert target.read_bytes()==b'user modified provider'
   gate.install_provider();assert target.read_bytes()==b'user modified provider'
   assert not seed.seed_audit(after)['mismatches']
   print('PASS real APK bytes: native seed integrity restored; previous VAST owner functions/controller unchanged; both migrations idempotent; actual updater SaveToFolder re-applies hooks to observed upstream revision; unknown user addon preserved. Controlled VFS, not playback/catalog approval.')
 finally:lab.close()

if __name__=='__main__':
 result=unittest.main(exit=False).result
 if not result.wasSuccessful():raise SystemExit(1)
 if os.environ.get('HOME_CURRENT_APK'):real_migration()
