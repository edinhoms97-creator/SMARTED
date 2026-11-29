#!/usr/bin/env python3
import tempfile
import unittest
import zipfile
from pathlib import Path
from compare_original_apk import compare


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name) / 'base.apk'
        self.output = Path(self.tmp.name) / 'output.apk'
        self.original = {
            'AndroidManifest.xml': b'original manifest',
            'assets/addons/skin.smartedtv.classic/xml/Home.xml': b'original skin',
            'assets/addons/script.smartedtv.ajustes/resources/qrcode.png': b'original qr',
            'assets/addons/service.smarted.bootstrap/ads_vast.py': b'old vast',
            'assets/addons/service.smarted.bootstrap/smart_ads.py': b'old routing',
            'classes.dex': b'original dex',
            'META-INF/CERT.SF': b'old signature',
            'META-INF/services/example': b'keep this',
        }
        self.write(self.base, self.original)

    def write(self, path, content):
        with zipfile.ZipFile(path, 'w') as archive:
            for key, value in content.items():
                archive.writestr(key, value)

    def test_only_ads_and_signatures_may_change(self):
        changed = dict(self.original, **{'classes.dex': b'new dex',
            'assets/addons/service.smarted.bootstrap/ads_vast.py': b'new vast',
            'META-INF/CERT.SF': b'new signature'})
        self.write(self.output, changed)
        report = compare(self.base, self.output)
        self.assertTrue(report['manifest_unchanged'])
        self.assertEqual({x['path'] for x in report['changes']},
                         {'classes.dex', 'assets/addons/service.smarted.bootstrap/ads_vast.py'})

    def test_protected_files_cannot_change(self):
        for name in ('AndroidManifest.xml', 'assets/addons/skin.smartedtv.classic/xml/Home.xml',
                     'assets/addons/script.smartedtv.ajustes/resources/qrcode.png', 'META-INF/services/example'):
            with self.subTest(name=name):
                self.write(self.output, dict(self.original, **{name: b'changed'}))
                with self.assertRaisesRegex(ValueError, 'Non-ad APK content changed'):
                    compare(self.base, self.output)

    def test_extra_or_removed_entries_fail(self):
        self.write(self.output, dict(self.original, **{'assets/extra': b'x'}))
        with self.assertRaisesRegex(ValueError, 'entries differ'):
            compare(self.base, self.output)
        missing = dict(self.original)
        del missing['AndroidManifest.xml']
        self.write(self.output, missing)
        with self.assertRaisesRegex(ValueError, 'entries differ'):
            compare(self.base, self.output)

    def test_duplicate_entries_fail(self):
        self.write(self.output, self.original)
        with zipfile.ZipFile(self.output, 'a') as z:
            with self.assertWarns(UserWarning):
                z.writestr('AndroidManifest.xml', b'other')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            compare(self.base, self.output)


if __name__ == '__main__':
    unittest.main()
