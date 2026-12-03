#!/usr/bin/env python3
"""Harness tests only: never import or execute any protected ad module."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import android_protected_trigger_diagnostic as diagnostic


class DiagnosticTests(unittest.TestCase):
    def test_matrix_has_five_distinct_items_and_both_restart_phases(self):
        rows = diagnostic.plan()
        self.assertEqual(len(rows), 32)
        for phase in (1, 2):
            group = [r for r in rows if r['phase'] == phase]
            self.assertEqual([r['selection'] for r in group[:5]], ['movie-%d' % n for n in range(1, 6)])
            self.assertEqual([r['selection'] for r in group[5:10]], ['channel-%d' % n for n in range(1, 6)])
            self.assertEqual([r['kind'] for r in group[10:13]], ['vod', 'live', 'vod'])
            self.assertEqual([r['selection'] for r in group[13:]], ['channel-1', 'channel-2', 'channel-1'])

    def test_no_observation_never_means_no_fill_or_completed(self):
        for row in diagnostic.plan():
            for field in ('vast_request', 'vast_response', 'no_fill', 'http_error', 'xml_error',
                          'creative_loaded', 'ad_started', 'impression', 'complete', 'content_opened'):
                self.assertEqual(row[field], diagnostic.UNKNOWN)

    def test_normalization_of_real_labels(self):
        self.assertEqual(diagnostic.normalize('[B]TV AO VÍVO[/B]'), 'tv ao vivo')

    def test_home_is_observed_after_delayed_system_window_without_activation(self):
        with patch.object(diagnostic, 'request', side_effect=[
                {'result': {'currentwindow': {'id': 13000, 'label': 'Sistema'}}},
                {'result': {'currentwindow': {'id': 10000, 'label': 'Home'}}}]) as rpc, \
             patch.object(diagnostic.time, 'sleep'):
            ready, observations = diagnostic.wait_original_home(attempts=3)
        self.assertTrue(ready)
        self.assertEqual(len(observations), 2)
        self.assertTrue(all(c.args[0] == 'GUI.GetProperties' for c in rpc.call_args_list))

    def test_unready_gui_never_becomes_home_from_ack_or_label(self):
        with patch.object(diagnostic, 'request', return_value={
                'result': {'currentwindow': {'id': 13000, 'label': 'Home'}}}), \
             patch.object(diagnostic.time, 'sleep'):
            ready, observations = diagnostic.wait_original_home(attempts=2)
        self.assertFalse(ready)
        self.assertEqual(len(observations), 2)

    def attempt(self, rpc):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            apk = root / 'candidate.apk'
            with zipfile.ZipFile(apk, 'w') as z:
                z.writestr('assets/addons/script.smartedtv.welcome/a/1080i/DialogWelcome.xml',
                           '<window><control id="312"><label>Assistir grátis</label><left>0</left><top>0</top><width>10</width><height>10</height></control>'
                           '<control id="906"><left>0</left><top>0</top><width>10</width><height>10</height></control></window>')
            digest = hashlib.sha256(apk.read_bytes()).hexdigest()
            import io
            from PIL import Image
            image = io.BytesIO()
            Image.new('RGB', (1920, 1080)).save(image, format='PNG')
            def adb(args, **kwargs):
                raw = image.getvalue() if 'screencap' in args else b'control_id=312 control_id=906'
                return subprocess.CompletedProcess(args, 0, raw, b'')
            with patch.object(diagnostic, 'APK_SHA', digest), \
                 patch.object(diagnostic, 'request', side_effect=rpc) as requests, \
                 patch.object(diagnostic.subprocess, 'run', side_effect=adb), \
                 patch.object(diagnostic.time, 'sleep'):
                result = diagnostic.run_diagnostic('fake-adb', root, apk)
            self.assertEqual(hashlib.sha256(apk.read_bytes()).hexdigest(), digest)
            saved = json.loads((root / 'protected-trigger/report.json').read_text())
            self.assertEqual(saved['blocker'], result['blocker'])
            self.assertTrue(all(r['status'] == 'not-run' for r in result['cases']))
            self.assertFalse(any(c.args[0] == 'Player.Open' for c in requests.call_args_list))
            return result

    def test_rpc_failure_stops_without_synthetic_playback(self):
        result = self.attempt(lambda *a, **k: {'transport_error': 'ConnectionRefusedError'})
        self.assertEqual(result['blocker'], 'existing-kodi-rpc-unavailable-no-settings-override')

    def test_hidden_welcome_does_not_cause_blind_click(self):
        def rpc(method, *args, **kwargs):
            if method == 'JSONRPC.Ping':
                return {'result': 'pong'}
            return {'result': {}}
        result = self.attempt(rpc)
        self.assertEqual(result['blocker'], 'original-free-choice-not-visible-no-speculative-tap')
        self.assertNotIn('free_choice_exact_geometry_tap', result)

    def test_existing_watchdog_home_does_not_trigger_tap_or_back(self):
        methods = []
        def rpc(method, *args, **kwargs):
            methods.append(method)
            if method == 'JSONRPC.Ping':
                return {'result': 'pong'}
            if method == 'GUI.GetProperties':
                return {'result': {'currentcontrol': {'label': 'Favoritos'},
                                   'currentwindow': {'id': 10000, 'label': 'Home'}}}
            return {'result': {}}
        with patch.dict(diagnostic.os.environ, {'SMARTED_VAST_STABILITY_DIAGNOSTIC': 'true'}):
            result = self.attempt(rpc)
        self.assertTrue(result['home_already_observed_without_welcome_cards'])
        self.assertFalse(result['free_choice_callback_confirmed'])
        self.assertNotIn('free_choice_exact_geometry_tap', result)
        self.assertFalse(any(m.startswith('Input.') for m in methods))
        self.assertIn('Files.GetDirectory', methods)

    def test_catalog_transport_timeout_is_not_ad_timeout_or_no_fill(self):
        def rpc(method, *args, **kwargs):
            if method == 'JSONRPC.Ping':
                return {'result': 'pong'}
            if method == 'GUI.GetProperties':
                return {'result': {'currentcontrol': {'label': 'Assistir grátis'}}}
            if method == 'Files.GetDirectory':
                return {'transport_error': 'TimeoutError: timed out'}
            return {'result': {}}
        result = self.attempt(rpc)
        self.assertEqual(result['blocker'], 'original-catalog-rpc-transport-error; not a VAST timeout or no-fill')
        self.assertTrue(all(r['vast_request'] == diagnostic.UNKNOWN for r in result['cases']))
        self.assertTrue(all(r['no_fill'] == diagnostic.UNKNOWN for r in result['cases']))

    def test_empty_catalog_is_blocker_not_provider_no_fill(self):
        def rpc(method, *args, **kwargs):
            if method == 'JSONRPC.Ping':
                return {'result': 'pong'}
            if method == 'GUI.GetProperties':
                return {'result': {'currentcontrol': {'label': 'Assistir grátis'}}}
            return {'result': {}}
        result = self.attempt(rpc)
        self.assertEqual(result['blocker'], 'five-distinct-playable-catalog-items-per-kind-not-discovered')
        self.assertTrue(all(r['no_fill'] == diagnostic.UNKNOWN for r in result['cases']))


if __name__ == '__main__':
    unittest.main(verbosity=2)
