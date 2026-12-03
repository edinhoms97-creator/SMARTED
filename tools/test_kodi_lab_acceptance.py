#!/usr/bin/env python3
"""Gate tests with synthetic inputs; these are NOT playback evidence."""
import unittest
from kodi_lab_acceptance import CYCLES,TRACKS,evaluate

class Tests(unittest.TestCase):
    def test_rpc_ack_is_not_execution_or_validation(self):
        r=evaluate({'execute':{'result':'OK'}},[])
        self.assertFalse(r['native_fixture_validated']);self.assertEqual(r['fixture_cycles_passed'],0)
    def test_five_returned_interrupted_receipts_are_not_success(self):
        cycles=[{'cycle':c,'finished':True,'receipt':{'exibido':True,'motivo':'interrompido'}} for c in CYCLES]
        r=evaluate({'status':'native-lab-cycles-recorded','tracker_start_confirmed':True,'native':{'cycles':cycles}},[])
        self.assertFalse(r['native_fixture_validated']);self.assertEqual(r['fixture_cycles_passed'],0)
    def fixture(self):
        cycles=[];rows=[]
        for c in CYCLES:
            cycles.append({'cycle':c,'finished':True,'receipt':{'exibido':True,'motivo':'concluido'}})
            for at,event in zip((0,6,12,18,24),TRACKS):
                rows.append({'cycle':c,'at':at,'event':'tracking-dispatch','name':event,'snapshot':{'file':'lab-ad','playing':True,'position':at,'duration':24.0}})
            rows.extend([{'cycle':c,'at':24.1,'event':'restore-request'},
                         {'cycle':c,'at':25,'event':'restore-return','confirmed':True,'snapshot':{'file':'lab-live' if c.startswith('live-') else 'lab-vod'}}])
        return {'status':'native-lab-cycles-recorded','tracker_start_confirmed':True,'native':{'cycles':cycles}},rows
    def test_complete_fixture_never_claims_production_correction(self):
        report,rows=self.fixture();r=evaluate(report,rows)
        self.assertTrue(r['native_fixture_validated']);self.assertFalse(r['correction_validated']);self.assertFalse(r['user_catalog_or_provider_validation'])
    def test_new_ad_path_with_old_content_timing_is_not_playback_proof(self):
        report,rows=self.fixture();rows[0]['snapshot']['duration']=120.0
        r=evaluate(report,rows);self.assertFalse(r['native_fixture_validated'])
        self.assertFalse(r['fixture_cycles'][0]['checks']['start_belongs_to_ad'])
    def test_false_start_on_channel_and_duplicate_return_rejected(self):
        report,rows=self.fixture();rows[0]['snapshot']['file']='lab-live'
        rows.append({'cycle':'live-1','at':25,'event':'restore-request'})
        r=evaluate(report,rows);self.assertFalse(r['native_fixture_validated']);self.assertEqual(r['fixture_cycles_passed'],3)
if __name__=='__main__':unittest.main()
