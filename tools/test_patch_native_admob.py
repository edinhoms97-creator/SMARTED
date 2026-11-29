#!/usr/bin/env python3
"""Static native DEX tests; Android ART/device testing is still required."""
import os
import unittest
import zipfile


@unittest.skipUnless(os.environ.get('ORIGINAL_APK'), 'requires pinned original APK and androguard')
class NativeTests(unittest.TestCase):
    def test_original_methods_are_neutralized_with_only_targeted_byte_changes(self):
        from androguard.core.dex import DEX
        from patch_native_admob import patch_dex, PROVIDER, SMART, APP, PREROLL
        expected = {
            'classes.dex': {(PROVIDER, 'attachInfo'): ['invoke-super', 'return-void']},
            'classes4.dex': {(SMART, 'init'): ['return-void'],
                             (SMART, 'adsPermitidos'): ['const/4', 'return'],
                             (APP, 'carregar'): ['return-void'], (PREROLL, 'carregar'): ['return-void']},
        }
        with zipfile.ZipFile(os.environ['ORIGINAL_APK']) as archive:
            for name, methods in expected.items():
                raw = archive.read(name)
                changed, spans = patch_dex(raw, name)
                self.assertEqual(len(raw), len(changed))
                self.assertEqual(len(spans), len(methods))
                dex = DEX(changed)
                found = {}
                for cls in dex.get_classes():
                    for method in cls.get_methods():
                        key = (cls.get_name(), method.get_name())
                        if key in methods:
                            insns = list(method.get_code().get_bc().get_instructions())
                            found[key] = [x.get_name() for x in insns[:len(methods[key])]]
                            if key == (PROVIDER, 'attachInfo'):
                                self.assertIn('Landroid/content/ContentProvider;->attachInfo', insns[0].get_output())
                self.assertEqual(found, methods)
                with self.assertRaisesRegex(ValueError, 'invalid DEX'):
                    patch_dex(raw[:-1] + bytes([raw[-1] ^ 1]), name)


if __name__ == '__main__':
    unittest.main()
