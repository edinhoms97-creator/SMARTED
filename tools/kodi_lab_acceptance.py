"""Read actual lab records conservatively. Never infer playback from RPC ACK.

A passing result validates only this disposable native fixture, NOT a corrective
APK, the user's channel/device, or provider accounting.
"""
import json
from pathlib import Path

CYCLES=('vod-before','live-1','live-2','live-3','vod-after')
TRACKS=('start','firstQuartile','midpoint','thirdQuartile','complete')


def is_ad_snapshot(snapshot):
    # Kodi can publish the new path while still exposing prior content timing.
    return snapshot.get('file')=='lab-ad' and snapshot.get('playing') is True and 23.9<=snapshot.get('duration',0)<=24.1


def evaluate(report,rows):
    results=[]
    receipts={c['cycle']:c for c in report.get('native',{}).get('cycles',[])}
    for name in CYCLES:
        events=[r for r in rows if r.get('cycle')==name]
        c=receipts.get(name,{})
        receipt=c.get('receipt',{})
        tracks=[r for r in events if r.get('event')=='tracking-dispatch' and r.get('name') in TRACKS]
        names=[r['name'] for r in tracks]
        restores=[r for r in events if r.get('event')=='restore-request']
        returns=[r for r in events if r.get('event')=='restore-return']
        first_ad=next((r for r in events if is_ad_snapshot(r.get('snapshot',{}))),None)
        complete=next((r for r in tracks if r.get('name')=='complete'),None)
        target='lab-live' if name.startswith('live-') else 'lab-vod'
        checks={
            'receipt_collected':c.get('finished') is True,
            'native_ad_identity_seen':first_ad is not None,
            'receipt_concluded':receipt.get('exibido') is True and receipt.get('motivo')=='concluido',
            'quartiles_in_order_once':names==list(TRACKS),
            'start_belongs_to_ad':bool(tracks and is_ad_snapshot(tracks[0].get('snapshot',{}))),
            'native_progress_18s_seen':any(is_ad_snapshot(r.get('snapshot',{})) and r['snapshot'].get('position',-1)>=18 for r in events),
            # Creative is 24.000 seconds; allow only small timestamp jitter.
            'complete_not_premature':bool(first_ad and complete and complete['at']-first_ad['at']>=22),
            'one_restore_after_complete':bool(len(restores)==1 and complete and restores[0]['at']>=complete['at']),
            'return_to_original_confirmed':bool(len(returns)==1 and returns[0].get('confirmed') is True and returns[0].get('snapshot',{}).get('file')==target),
        }
        results.append({'cycle':name,'checks':checks,'passed':all(checks.values())})
    return {'status':report.get('status','missing-native-report'),
            'tracker_start_confirmed':report.get('tracker_start_confirmed') is True,
            'fixture_cycles':results,'fixture_cycles_passed':sum(r['passed'] for r in results),
            'native_fixture_validated':report.get('status')=='native-lab-cycles-recorded' and report.get('tracker_start_confirmed') is True and all(r['passed'] for r in results),
            'correction_validated':False,'user_catalog_or_provider_validation':False}


def main(root):
    root=Path(root);p=root/'native-live-vast.json';events=root/'native-lab-events.jsonl'
    report=json.loads(p.read_text()) if p.exists() else {}
    rows=[json.loads(s) for s in events.read_text().splitlines()] if events.exists() else []
    result=evaluate(report,rows)
    (root/'native-lab-acceptance.json').write_text(json.dumps(result,indent=2)+'\n')
    print('::notice title=Native playback acceptance gate::'+json.dumps(result))
    if not result['native_fixture_validated']:raise SystemExit('NOT APPROVED: actual native ad identity, complete quartiles and single confirmed restore required')

if __name__=='__main__':
    import sys
    main(sys.argv[1])
