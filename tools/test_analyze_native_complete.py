#!/usr/bin/env python3
"""Offline evidence/analysis regression tests. No native playback is executed."""
import json,unittest
from pathlib import Path
from analyze_native_complete import analyze

ROOT=Path(__file__).resolve().parents[1]
EVIDENCE=ROOT/'docs/evidence/native-complete'

class Tests(unittest.TestCase):
    def setUp(self):
        self.events=[json.loads(s) for s in (ROOT/'docs/evidence/live-vast-forensics/eighth-native-events.jsonl').read_text().splitlines()]
        self.close=json.loads((EVIDENCE/'native-close-log.json').read_text())
        self.contract=json.loads((EVIDENCE/'source-contract.json').read_text())
        self.http=[json.loads(s) for s in (ROOT/'docs/evidence/live-vast-forensics/eighth-fixture-mp4-http.jsonl').read_text().splitlines()]
    def test_existing_records_show_four_eof_and_one_timeout_not_five_completes(self):
        r=analyze(self.events,self.close,self.contract,self.http)
        self.assertEqual(sum(c['native_eof_before_next_open'] for c in r['cycles']),4)
        self.assertEqual([c['cycle'] for c in r['cycles'] if c['receipt_reason']=='timeout-anuncio'],['live-2'])
        self.assertEqual(sum(c['complete_dispatches'] for c in r['cycles']),0)
        self.assertEqual(sum(len(c['native_ended_captured']) for c in r['cycles']),2)
        self.assertTrue(all(not c['original_observer_calls'] for c in r['cycles']))
        self.assertFalse(r['exclusive_live_defect_proven'])
    def test_contract_matches_bytes_used_by_last_native_run(self):
        original=json.loads((ROOT/'docs/evidence/live-vast-forensics/eighth-attempt.json').read_text())
        for name,module in self.contract['modules'].items():self.assertEqual(module['sha256'],original['original_module_hashes'][name])
        self.assertEqual(original['apk_sha256'],self.contract['apk_sha256'])
        self.assertTrue(self.contract['offline_parser_check']['complete_mapped_to_selected_creative'])
        self.assertFalse(self.contract['playback_test']);self.assertFalse(self.contract['pixels_sent'])
    def test_75_percent_does_not_establish_natural_end(self):
        events=[{'cycle':'live-1','at':18,'event':'tracking-dispatch','name':'thirdQuartile',
                 'snapshot':{'file':'lab-ad','playing':True,'position':18,'duration':24}}]
        r=analyze(events,{'log':{'selected':[]}},self.contract,[])
        live=r['cycles'][1]
        self.assertFalse(live['native_eof_before_next_open']);self.assertFalse(live['native_playback_approved'])
        self.assertFalse(live['rendering_of_all_600_frames_proven']);self.assertEqual(live['complete_dispatches'],0)
    def test_eof_of_next_content_must_not_be_assigned_to_ad(self):
        log={'log':{'selected':[{'text':'VideoPlayer::OpenFile: http://10.0.2.2:18765/ad.mp4?cycle=live-1'},
                                {'text':'VideoPlayer::OpenFile: http://10.0.2.2:18765/content.mp4'},
                                {'text':'Process - eof reading from demuxer'},
                                {'text':'VideoPlayer: eof, waiting for queues to empty'}]}}
        r=analyze([],log,self.contract,[])
        self.assertFalse(r['cycles'][1]['native_eof_before_next_open'])
if __name__=='__main__':unittest.main()
