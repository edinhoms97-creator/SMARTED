#!/usr/bin/env python3
"""Offline correlation of EXISTING trace, native EOF log, and source contract.

No player, callback injection, network traffic, media generation, or app edits.
EOF is not a rendered-frame counter; 75% and elapsed time are NOT completion.
"""
import json,re,sys
from pathlib import Path

CYCLES=('vod-before','live-1','live-2','live-3','vod-after')


def analyze(events,close_log,contract,http_rows):
    log=next(iter(close_log.values()))
    native=log['selected'];opens=[i for i,r in enumerate(native) if 'VideoPlayer::OpenFile:' in r['text']]
    segments={}
    for a,b in zip(opens,opens[1:]+[len(native)]):
        text=native[a]['text']
        match=re.search(r'/ad\.mp4\?cycle=([a-z0-9-]+)',text)
        if match:segments[match.group(1)]=native[a:b]
    cycles=[]
    for cycle in CYCLES:
        rows=[r for r in events if r.get('cycle')==cycle]
        returns=[r for r in rows if r.get('event')=='ad-playback-return']
        result=returns[0] if len(returns)==1 else {}
        restores=[r for r in rows if r.get('event')=='restore-request']
        complete=[r for r in rows if r.get('event')=='tracking-dispatch' and r.get('name')=='complete']
        ended=[r for r in rows if r.get('event')=='native-ended']
        original=[r for r in rows if r.get('event')=='callback-or-owner-call' and r.get('owner')=='_AdEvents']
        eof=[r for r in segments.get(cycle,[]) if 'Process - eof reading from demuxer' in r['text']]
        drain=[r for r in segments.get(cycle,[]) if 'VideoPlayer: eof, waiting for queues to empty' in r['text']]
        snapshots=[r['snapshot'] for r in rows if isinstance(r.get('snapshot'),dict) and r['snapshot'].get('file')=='lab-ad' and 23.9<=r['snapshot'].get('duration',0)<=24.1]
        reason=result.get('reason',result.get('receipt',{}).get('motivo'))
        if reason=='timeout-anuncio':classification='timeout; natural completion not established'
        elif eof and drain:classification='native EOF path observed; original observer did not recognize completion'
        else:classification='insufficient native terminal evidence'
        cycles.append({'cycle':cycle,'receipt_reason':reason,'receipt_loop_seconds':result.get('receipt',{}).get('segundos'),
            'native_eof_before_next_open':bool(eof),'native_eof_rows':eof,'native_queue_drain_rows':drain,
            'classification':classification,'rendering_of_all_600_frames_proven':False,
            'native_ended_captured':ended,'original_observer_calls':original,
            'original_observer_flags_on_return':result.get('observer_flags'),
            'ad_return_at':result.get('at'),'restore_requests':restores,
            'ended_delivery_after_return_seconds':[round(r['at']-result['at'],3) for r in ended] if result else [],
            'max_reported_ad_position':max((s.get('position',0) for s in snapshots),default=None),
            'complete_dispatches':len(complete),'complete_pixels_received':sum(r.get('message','').startswith('PIXEL /pixel/complete?cycle='+cycle) for r in http_rows),
            'native_playback_approved':False})
    return {'evidence_run':46492390103,'base_commit':'48404f1','analysis_kind':'offline, existing records only',
        'original_apk_sha256':contract['apk_sha256'],
        'parser_contract':contract['offline_parser_check'],
        'cycles':cycles,'confirmed_immediate_complete_blocker':'No receipt reason is concluido; complete dispatch branch was never reached.',
        'thread_delivery_mechanism':'Original _AdEvents created in smarted-vast-preroll; default wait is time.sleep. Main observer pumps xbmc.sleep in MainThread. Kodi callback handler is bound to creator thread.',
        'runtime_native_queue_inspected':False,'exclusive_live_defect_proven':False,
        'production_fix_applied':False,'apk_generated':False,'callback_pumping_AB_test_executed':False,
        'caution':'Native EOF proves end-of-input path, not that every frame was rendered. Missing native-ended is not proof Kodi never emitted it. No 75%=>complete inference.'}

if __name__=='__main__':
    root=Path(sys.argv[1]);events=[json.loads(s) for s in (root/'docs/evidence/live-vast-forensics/eighth-native-events.jsonl').read_text().splitlines()]
    evidence=root/'docs/evidence/native-complete'
    close=json.loads((evidence/'native-close-log.json').read_text());contract=json.loads((evidence/'source-contract.json').read_text())
    http=[json.loads(s) for s in (root/'docs/evidence/live-vast-forensics/eighth-fixture-mp4-http.jsonl').read_text().splitlines()]
    result=analyze(events,close,contract,http)
    (evidence/'analysis.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({'cycles':[(r['cycle'],r['classification'],r['complete_dispatches']) for r in result['cycles']],
        'exclusive_live_defect_proven':result['exclusive_live_defect_proven']}))
