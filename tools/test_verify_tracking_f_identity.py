#!/usr/bin/env python3
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import verify_tracking_f_identity as tool


class IdentityTests(unittest.TestCase):
    def check_hash(self, raw, expected):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'input'
            p.write_bytes(raw)
            result = tool.hashes(p)
            self.assertEqual(result['dropbox_content_hash'], expected)
            self.assertEqual(result['sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(result['size'], len(raw))

    def test_empty_dropbox_hash(self):
        self.check_hash(b'', hashlib.sha256(b'').hexdigest())

    def test_single_block_uses_binary_digest_not_hex(self):
        self.check_hash(b'abc', hashlib.sha256(hashlib.sha256(b'abc').digest()).hexdigest())

    def test_exact_block_boundary(self):
        raw = b'a' * tool.BLOCK
        self.check_hash(raw, hashlib.sha256(hashlib.sha256(raw).digest()).hexdigest())

    def test_multiple_blocks_include_partial_tail(self):
        a, b = b'a' * tool.BLOCK, b'tail'
        self.check_hash(a+b, hashlib.sha256(hashlib.sha256(a).digest()+hashlib.sha256(b).digest()).hexdigest())

    def test_size_alone_cannot_authorize_base(self):
        self.assertFalse(tool.accepted(dict(size=tool.SIZE, dropbox_content_hash='0'*64)))
        self.assertFalse(tool.accepted(dict(size=0, dropbox_content_hash=tool.DROPBOX_HASH)))
        self.assertTrue(tool.accepted(dict(size=tool.SIZE, dropbox_content_hash=tool.DROPBOX_HASH)))

    def test_wrong_apk_cannot_be_backed_up_as_base(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); apk=p/'wrong.apk';apk.write_bytes(b'not the official APK')
            with self.assertRaises(ValueError):tool.audit(apk,p/'out',{})
            self.assertFalse((p/'out').exists())

    def test_audit_is_read_only_and_freezes_whole_bootstrap(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);apk=p/'synthetic.apk';out=p/'out';out.mkdir()
            with zipfile.ZipFile(apk,'w') as z:
                z.writestr(tool.PREFIX+'service.py','print("DO NOT EXECUTE")\n')
                z.writestr(tool.PREFIX+'settings.xml','<settings/>')
                z.writestr('lib/arm64-v8a/libtest.so',b'fixture')
            before=apk.read_bytes();record=tool.hashes(apk)
            with patch.object(tool,'SIZE',record['size']),patch.object(tool,'DROPBOX_HASH',record['dropbox_content_hash']):
                result=tool.audit(apk,out,{})
            self.assertEqual(before,apk.read_bytes())
            self.assertEqual(before,(out/'backup/SMARTEDTV-TRACKING-F.apk').read_bytes())
            self.assertIn(tool.PREFIX+'settings.xml',result['protected'])
            self.assertFalse(result['repository_full_source_correspondence_proven'])
            self.assertFalse(result['application_code_executed'])


if __name__=='__main__':unittest.main(verbosity=2)
