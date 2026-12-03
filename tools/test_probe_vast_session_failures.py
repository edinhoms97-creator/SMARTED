#!/usr/bin/env python3
"""Controlled fault proofs, never native/provider approval."""
import hashlib
from pathlib import Path
import unittest
from probe_vast_session_failures import SMART_SHA, load_monitor, reproduce, rules_sequence
from android_protected_trigger_diagnostic import stability_plan

ROOT=Path('.cache/vast-external-only/reference')


class MatrixTests(unittest.TestCase):
    def test_required_twenty_rows_include_real_restart_and_no_second_selection(self):
        rows=stability_plan();self.assertEqual(len(rows),20)
        for phase in (1,2):
            group=[r for r in rows if r['phase']==phase]
            self.assertEqual(group[4]['operation'],'observe-return-no-selection')
            self.assertEqual(group[-1]['operation'],'restart')
            self.assertEqual(sum(r['operation']=='select' for r in group),7)
        self.assertTrue(all(r['complete']=='unknown-not-observed' for r in rows))


@unittest.skipUnless((ROOT/'smart_ads.py').exists(),'Exact preserved sources required')
class FaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.text=(ROOT/'smart_ads.py').read_text();assert hashlib.sha256(cls.text.encode()).hexdigest()==SMART_SHA
    def test_thread_start_failure_reproduces_stuck_flag_and_blocks_new_content(self):
        r=reproduce(self.text,'thread-start-failure');self.assertTrue(r['em_vast_after_failure']);self.assertFalse(r['next_content_dispatch_result']);self.assertEqual(r['state']['opens'],0)
    def test_return_bookkeeping_failure_reproduces_stuck_flag(self):
        r=reproduce(self.text,'return-key-failure');self.assertTrue(r['em_vast_after_failure']);self.assertFalse(r['lock_held_after_failure']);self.assertFalse(r['next_content_dispatch_result'])
    def test_normal_negative_dispatch_does_not_stick_in_controlled_harness(self):
        r=reproduce(self.text,'normal-no-fill');self.assertFalse(r['em_vast_after_failure']);self.assertEqual(r['state']['cancel'],1)
    def test_normal_success_double_is_not_native_playback_evidence(self):
        r=reproduce(self.text,'normal-success-double');self.assertFalse(r['native']);self.assertFalse(r['em_vast_after_failure'])
    def test_different_content_eligible_but_same_return_not_new_opportunity(self):
        r=rules_sequence((ROOT/'ads_regra.py').read_text());self.assertEqual(r['interval'],0);self.assertEqual([x['eligible'] for x in r['selections']],[True,True,True,True,False,True,True,True]);self.assertTrue(r['different_content_after_failure_eligible'])
    def test_changed_source_cannot_be_called_exact(self):
        with self.assertRaises(ValueError):load_monitor(self.text+'\n','thread-start-failure')


if __name__=='__main__':unittest.main(verbosity=2)
