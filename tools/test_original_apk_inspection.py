#!/usr/bin/env python3
"""Tests for read-only inspection and fail-closed original-APK handling."""
import hashlib
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from inspect_original_ads import inventory

ROOT = Path(__file__).resolve().parent.parent


class OriginalApkInspectionTests(unittest.TestCase):
    def test_inventory_is_read_only_and_does_not_print_content(self):
        with tempfile.TemporaryDirectory() as temp:
            apk = Path(temp) / 'base.apk'
            secret = 'EXAMPLE-SECRET-DO-NOT-OUTPUT'
            with zipfile.ZipFile(apk, 'w') as archive:
                archive.writestr('assets/addons/service.smarted.bootstrap/smart_ads.py',
                                 'admob = "' + secret + '"')
                archive.writestr('classes.dex', b'admob google.android.gms.ads')
            before = hashlib.sha256(apk.read_bytes()).hexdigest()
            report = inventory(apk)
            self.assertEqual(before, hashlib.sha256(apk.read_bytes()).hexdigest())
            self.assertEqual(report['candidates'][0][0], 'assets/addons/service.smarted.bootstrap/smart_ads.py')
            self.assertEqual(report['dex'][0][0], 'classes.dex')
            self.assertNotIn(secret, str(report))

    def test_manifest_reports_all_providers_and_ad_components(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = Path(temp) / 'AndroidManifest.xml'
            manifest.write_text('''<manifest xmlns:android="http://schemas.android.com/apk/res/android">
            <application><provider android:name="com.google.android.gms.ads.MobileAdsInitProvider"/>
            <provider android:name="test.other.SecretProvider"/></application></manifest>''')
            output = subprocess.check_output([sys.executable, str(ROOT / 'tools/inspect_original_ads.py'),
                                              'unused.apk', '--manifest', str(manifest)], text=True)
            self.assertIn('MobileAdsInitProvider', output)
            self.assertIn('SecretProvider', output)

    def test_old_overlay_build_is_explicitly_blocked(self):
        script = (ROOT / 'tools/build-universal-apk.sh').read_text()
        self.assertLess(script.index('exit 1'), script.index('apk_pipeline.py prepare'))
        workflow = (ROOT / '.github/workflows/build-universal-apk.yml').read_text()
        self.assertNotIn('bash tools/build-universal-apk.sh 2>&1', workflow)
        self.assertIn('bash tools/build-original-apk.sh 2>&1', workflow)
        new = (ROOT / 'tools/build-original-apk.sh').read_text()
        self.assertIn('compare_original_apk.py', new)
        self.assertIn('--verify-ads', new)
        self.assertNotIn('apk_pipeline.py prepare', new)


if __name__ == '__main__':
    unittest.main()
