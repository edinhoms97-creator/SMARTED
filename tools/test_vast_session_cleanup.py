#!/usr/bin/env python3
"""Regression of exact monitor before/after patch. No real ad events or pixels."""
import hashlib
import json
from pathlib import Path
import struct
import threading
import types
import unittest
from unittest.mock import patch
import probe_vast_callback_cycles as callbacks
from probe_vast_session_failures import reproduce
from patch_vast_session_cleanup import patch_source, manifest_components, DISABLED, ENTRY

ROOT=Path('.cache/vast-external-only/reference')


class SessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=(ROOT/'smart_ads.py').read_text()
        cls.rules=(ROOT/'ads_regra.py').read_text()
        cls.candidate=patch_source(cls.original)

    def harness(self, fault=None):
        # Only the test harness's provenance constant is replaced; no runtime
        # source, app module, engine or APK is monkeypatched.
        with patch.object(callbacks,'SMART_SHA',hashlib.sha256(self.candidate.encode()).hexdigest()):
            return callbacks.Harness(self.candidate,self.rules,fault)

    def test_before_start_error_is_reproduced(self):
        r=reproduce(self.original,'thread-start-failure')
        self.assertTrue(r['em_vast_after_failure']);self.assertFalse(r['next_content_dispatch_result'])

    def test_before_finally_error_is_reproduced(self):
        r=reproduce(self.original,'return-key-failure')
        self.assertTrue(r['em_vast_after_failure']);self.assertFalse(r['next_content_dispatch_result'])

    def test_start_failure_releases_and_next_movie_and_channel_try(self):
        h=self.harness('thread-start-failure')
        first=h.select('movie-A');self.assertFalse(first['em_vast_after_worker']);self.assertEqual(first['engine_calls_delta'],0)
        h.fault=None
        for content in ('movie-B','channel-B'):
            r=h.select(content);self.assertEqual(r['engine_calls_delta'],1);self.assertFalse(r['em_vast_after_worker'])

    def test_normalization_failure_releases_and_same_channel_not_duplicated(self):
        h=self.harness('return-key-failure')
        r=h.select('channel-A');self.assertFalse(r['em_vast_after_worker']);self.assertEqual(r['engine_calls_delta'],1)
        self.assertFalse(r['worker_exceptions'])
        h.fault=None
        r=h.select('channel-A',observe_only=True);self.assertEqual(r['engine_calls_delta'],0)
        for content in ('channel-B','movie-B'):
            r=h.select(content);self.assertEqual(r['engine_calls_delta'],1);self.assertFalse(r['em_vast_after_worker'])

    def test_all_engine_terminal_doubles_release_without_fake_tracking(self):
        h=self.harness()
        for mode in ('success-result-double','timeout-false-result-double','failure-false-result-double','cancel-false-result-double','interrupted-false-result-double','engine-exception-double'):
            for kind in ('movie','channel'):
                r=h.select(kind+'-'+mode,mode)
                self.assertFalse(r['em_vast_after_worker']);self.assertFalse(r['vast_lock_held']);self.assertEqual(r['tracking_pixels_sent'],0)
                r=h.select(kind+'-next-'+mode);self.assertEqual(r['engine_calls_delta'],1)

    def test_duplicate_callbacks_during_worker_do_not_open_another(self):
        h=self.harness();r=h.select('channel-A')
        self.assertEqual(r['engine_calls_delta'],1);self.assertEqual(r['worker_starts_delta'],1)

    def test_normal_return_and_alternation_after_monitor_reinstantiation(self):
        h=self.harness()
        for phase in (1,2):
            if phase==2:h.restart_monitor()
            for content in ('movie-A','movie-B','movie-C','channel-A'):
                self.assertEqual(h.select(content)['engine_calls_delta'],1)
            self.assertEqual(h.select('channel-A',observe_only=True)['engine_calls_delta'],0)
            for content in ('channel-B','channel-C','movie-D'):
                self.assertEqual(h.select(content)['engine_calls_delta'],1)

    def test_completed_worker_token_cannot_replay(self):
        h=self.harness();h.select('channel-A');token=h.monitor._vast_token;before=h.opens
        self.assertFalse(h.monitor._ciclo_vast('unused',None,'channel-A',token))
        self.assertEqual(h.opens,before);self.assertFalse(h.monitor._em_vast)

    def test_old_worker_cannot_mutate_new_session(self):
        h=self.harness();h.select('channel-A');old=h.monitor._vast_token
        new=object();h.monitor._vast_token=new;h.monitor._em_vast=True
        h.monitor._volta_vast_chave='channel-B';before=h.opens
        self.assertFalse(h.monitor._ciclo_vast('unused',None,'channel-A',old))
        self.assertIs(h.monitor._vast_token,new);self.assertTrue(h.monitor._em_vast)
        self.assertEqual(h.monitor._volta_vast_chave,'channel-B');self.assertEqual(h.opens,before)

    def test_old_start_error_cannot_clear_new_session(self):
        h=self.harness();new=object()
        class LateFailure:
            def __init__(self,**kwargs):pass
            def start(self):
                h.monitor._vast_token=new;h.monitor._em_vast=True
                raise RuntimeError('controlled late old start error')
        h.env['threading']=types.SimpleNamespace(Lock=threading.Lock,Thread=LateFailure)
        self.assertFalse(h.monitor._disparar('unused',None))
        self.assertTrue(h.monitor._em_vast);self.assertIs(h.monitor._vast_token,new)

    def test_unexpected_normalization_fallback_error_also_releases(self):
        h=self.harness('return-key-failure')
        class InvalidPath:
            def __str__(self):raise ValueError('controlled str failure')
        h.path=InvalidPath();h.release.set()
        # Direct synchronous monitor path, no fictitious native playback.
        with self.assertRaises(ValueError):h.monitor._ciclo_vast('unused',None,h.path)
        self.assertFalse(h.monitor._em_vast);self.assertFalse(h.monitor._vast_lock.locked())

    def test_changed_or_already_patched_source_fails_closed(self):
        with self.assertRaises(ValueError):patch_source(self.original+'\n')
        with self.assertRaises(ValueError):patch_source(self.candidate)


class ManifestTests(unittest.TestCase):
    def fixture(self, existing=False):
        names=['enabled','name','http://schemas.android.com/apk/res/android','activity','provider','service']+sorted(DISABLED)
        encoded=[];offsets=[];position=0
        for s in names:
            b=s.encode();v=bytes([len(s),len(b)])+b+b'\0';offsets.append(position);encoded.append(v);position+=len(v)
        raw=b''.join(encoded);raw+=b'\0'*((-len(raw))%4)
        start=28+4*len(names);size=start+len(raw)
        pool=struct.pack('<HHIIIIII',1,28,size,len(names),0,0x100,start,0)+struct.pack('<'+'I'*len(offsets),*offsets)+raw
        resource=struct.pack('<HHIII',0x180,8,16,0x0101000e,0x01010003)
        nodes=[]
        for name in sorted(DISABLED):
            tag='provider' if name.endswith('Provider') else 'service' if name.endswith('Service') else 'activity'
            attrs=struct.pack('<IIIHBBI',2,1,0xffffffff,8,0,3,names.index(name))
            if existing:attrs+=struct.pack('<IIIHBBI',2,0,0xffffffff,8,0,0x12,0xffffffff)
            count=2 if existing else 1
            nodes.append(struct.pack('<HHIII',0x102,16,36+len(attrs),1,0xffffffff)+struct.pack('<IIHHHHHH',0xffffffff,names.index(tag),20,20,count,0,0,0)+attrs)
            nodes.append(struct.pack('<HHIIIII',0x103,16,24,1,0xffffffff,0xffffffff,names.index(tag)))
        body=pool+resource+b''.join(nodes)
        return struct.pack('<HHI',3,8,8+len(body))+body

    def test_add_disabled_attribute_without_rebuilding_other_chunks(self):
        before=self.fixture();after,report=manifest_components(before,True)
        _,parsed=manifest_components(after)
        self.assertEqual(set(report),DISABLED)
        self.assertTrue(all(not v['enabled_before'] for v in parsed.values()))
        self.assertEqual(len(after)-len(before),20*len(DISABLED))

    def test_existing_enabled_attributes_are_replaced_not_duplicated(self):
        before=self.fixture(existing=True);after,_=manifest_components(before,True)
        self.assertEqual(len(after),len(before))
        self.assertEqual(manifest_components(after,True)[0],after)

    def test_wrong_xml_rejected(self):
        with self.assertRaises(ValueError):manifest_components(b'not Android binary XML')


if __name__=='__main__':unittest.main(verbosity=2)
