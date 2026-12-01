#!/usr/bin/env python3
"""Restore shared ad engine BYTES from known working APK. Live-only wrapper.
Never build on top of 97e16a6's monitor gates; no patches from unrelated versions.
"""
import argparse,ast,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE
BASE_SHA='fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e'
PREFIX='assets/addons/service.smarted.bootstrap/'
LIVE=PREFIX+'vast_live.py';NEW=PREFIX+'live_return.py'
BASE_HELPER=Path('android-build/live-callback/vast_live.py')
HELPER=Path('android-build/live-orchestration/live_return.py')
CAPTURE="""        # Capture failures must NEVER prevent the original ad request.
        channel = None
        try:
            from live_return import capture
            channel = capture(estado, log=log)
        except Exception as error:
            _live_event(log, 'channel-capture-failed', error=type(error).__name__)
"""
RETURN="""        if receipt.get('motivo') == 'concluido' and receipt.get('live_native_end_confirmed'):
            confirmed = False
            try:
                from live_return import reopen
                confirmed = reopen(channel or dict(estado, route=estado.get('caminho', ''),
                                                   original_path=estado.get('caminho', '')),
                                   receipt.get('url_anuncio', ''), log=log,
                                   dormir=dormir, agora=vast._agora)
            except Exception as error:
                _live_event(log, 'channel-reopen-failed', error=type(error).__name__)
            receipt['conteudo_devolvido'] = confirmed
            receipt['retomada_confirmada'] = confirmed
            receipt['live_fresh_reopen'] = True
            receipt['live_fresh_reopen_confirmed'] = confirmed
            return receipt
"""
def sha(data):return hashlib.sha256(data).hexdigest()
def transform(source):
    if source!=BASE_HELPER.read_text():raise ValueError('Not known working VAST helper')
    anchor='    try:\n        def play(ad, **kwargs):'
    if source.count(anchor)!=1:raise ValueError('Unknown wrapper')
    result=source.replace(anchor,'    try:\n'+CAPTURE+'        def play(ad, **kwargs):',1)
    anchor='        # Never clobber an unrelated user-selected stream.'
    if result.count(anchor)!=1:raise ValueError('Unknown return')
    result=result.replace(anchor,RETURN+anchor,1)
    # Textually removing only the two live orchestration insertions MUST
    # reproduce all baseline source, not just similar functions or behavior.
    if result.replace(CAPTURE,'',1).replace(RETURN,'',1)!=source:raise ValueError('Ad execution/recovery changed')
    compile(result,'<only-live-return>','exec');return result

def compare(base,output,folder=None):
    if sha(Path(base).read_bytes())!=BASE_SHA:raise ValueError('Wrong working-ad baseline')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output) as b:
        old,new=inventory(a),inventory(b)
        changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        if changed!=sorted([LIVE,NEW]):raise ValueError('Forbidden shared/unrelated changes '+repr(changed))
        if b.read(LIVE).decode()!=transform(a.read(LIVE).decode()):raise ValueError('Unknown wrapper change')
        if b.read(NEW)!=HELPER.read_bytes():raise ValueError('Unknown orchestrator')
        if PREFIX+'live_reopen.py' in new:raise ValueError('Rejected previous monitor hook module present')
        rows=[dict(path=k,before_sha256=old.get(k),after_sha256=new.get(k),identical=old.get(k)==new.get(k)) for k in sorted(old.keys()|new.keys())]
        protected={name:sha(b.read(PREFIX+name)) for name in ('smart_ads.py','ads_vast.py','ads_regra.py','ao_vivo.py') if PREFIX+name in new}
    r={'base_build':46532120419,'base_commit':'b9cf4f135ea1577553f7cc51d64329860192d9be','base_sha256':BASE_SHA,
       'apk_sha256':sha(Path(output).read_bytes()),'changed':changed,'preserved_entries':sum(x['identical'] for x in rows),
       'shared_smart_ads_ads_vast_ads_regra_ao_vivo_byte_identical':True,'no_shared_monitor_hooks_or_skip_tokens':True,
       'vast_playback_callbacks_tracking_watchdogs_text_identical':True,'original_error_timeout_recovery_text_identical':True,
       'vod_admob_frequency_and_return_window_unchanged':True,'protected_module_sha256':protected}
    if folder:
        folder=Path(folder);(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n');(folder/'preservation.json').write_text(json.dumps(r,indent=2)+'\n')
    return r

def build(base,out,folder):
    base,out,folder=map(Path,(base,out,folder));folder.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Only known working-ad baseline accepted')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename)
            if info.filename==LIVE:
                before=data.decode();after=transform(before);data=after.encode()
                (folder/'vast_live.py.diff').write_text(''.join(difflib.unified_diff(before.splitlines(True),after.splitlines(True),fromfile='known-working/vast_live.py',tofile='only-live-return/vast_live.py')))
            b.writestr(info,data)
        b.writestr(NEW,HELPER.read_bytes())
    print('::notice title=Restored ads source preservation::'+json.dumps(compare(base,out,folder)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('--folder',required=True);a=p.parse_args();build(a.base,a.output,a.folder)
