#!/usr/bin/env python3
"""Telemetry classification only, not catalog/playback evidence."""
import hashlib
import unittest
from android_home_catalog_diagnostic import inspect_runtime_provider


class EvidenceTests(unittest.TestCase):
    def test_timeout_marker_is_not_provider_bytes_or_absent_hooks(self):
        for code in (None, 1):
            result = inspect_runtime_provider(code, b'timeout', {})
            self.assertEqual(result['read_status'], 'unavailable')
            for field in ('provider_sha256', 'handoffs', 'update_persistence', 'matches_hash_pinned_migrated_payload'):
                self.assertNotIn(field, result)

    def test_successful_read_keeps_hash_even_if_source_cannot_be_unpacked(self):
        raw = b'invalid-provider'
        digest = hashlib.sha256(raw).hexdigest()
        result = inspect_runtime_provider(0, raw, {'known': digest})
        self.assertEqual(result['read_status'], 'ok')
        self.assertEqual(result['provider_sha256'], digest)
        self.assertTrue(result['matches_hash_pinned_migrated_payload'])
        self.assertIn('inspection_error', result)


if __name__ == '__main__': unittest.main()
