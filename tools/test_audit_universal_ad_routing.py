#!/usr/bin/env python3
"""Static AST audit tests only. Not simulated native/device/license results."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from audit_universal_ad_routing import routing_contract, audit

COMMON='''
def perfil_dispositivo():
    return 'external-detector-present'
def vip_ativo():
    return vip.ativa()
def mostrar_preroll():
    if vip_ativo(): return False
def mostrar_abertura():
    if vip_ativo(): return False
'''


class StaticAuditTests(unittest.TestCase):
    def test_unconditional_vast_is_conflict_despite_detector(self):
        r=routing_contract(COMMON+"\ndef motor_anuncio(agora=None):\n    return (MOTOR_VAST, 'fixed')\n",'ENABLED = False\n')
        self.assertTrue(r['unconditional_vast']);self.assertTrue(r['detector_present'])
        self.assertEqual(r['status'],'blocked-frozen-routing');self.assertFalse(r['admob_config_enabled'])
    def test_branched_router_not_falsely_reported_as_unconditional(self):
        r=routing_contract(COMMON+"\ndef motor_anuncio(agora=None):\n    if mobile(): return MOTOR_ADMOB, 'mobile'\n    return MOTOR_VAST, 'tv'\n",'ENABLED = True\n')
        self.assertFalse(r['unconditional_vast']);self.assertEqual(r['status'],'requires-manual-analysis')
    def test_vip_call_is_reported_as_static_guard_not_runtime_pass(self):
        r=routing_contract(COMMON+"\ndef motor_anuncio():\n    return MOTOR_VAST, 'fixed'\n",'ENABLED = False\n')
        self.assertTrue(all(v['calls_vip_ativo'] for v in r['vip_guards'].values()))
        self.assertNotIn('license_runtime_passed',r)
    def test_missing_config_not_assumed_enabled(self):
        r=routing_contract(COMMON+"\ndef motor_anuncio():\n    return MOTOR_VAST, 'fixed'\n",'OTHER = True\n')
        self.assertIsNone(r['admob_config_enabled'])
    def test_wrong_binary_rejected_without_backup(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);apk=root/'wrong.apk';apk.write_bytes(b'wrong')
            with self.assertRaises(ValueError):audit(apk,root/'out')
            self.assertFalse((root/'out').exists());self.assertEqual(apk.read_bytes(),b'wrong')
    @unittest.skipUnless(Path('.cache/vast-external-only/reference/smart_ads.py').is_file(),'Exact preserved source unavailable locally')
    def test_exact_preserved_source_matches_signed_apk_manifest(self):
        root=Path('.cache/vast-external-only/reference');data=(root/'smart_ads.py').read_bytes()
        self.assertEqual(hashlib.sha256(data).hexdigest(),'7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36')
        r=routing_contract(data.decode(),(root/'ads_admob.py').read_text())
        self.assertTrue(r['unconditional_vast']);self.assertFalse(r['admob_config_enabled'])


if __name__=='__main__':unittest.main(verbosity=2)
