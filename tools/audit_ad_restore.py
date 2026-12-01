#!/usr/bin/env python3
"""Compare exact APKs: working ads, rejected shared-hook version, restored ads.
Offline; no provider URLs are fetched, no playback or tracking is executed.
"""
import ast,difflib,hashlib,json,sys,zipfile
from pathlib import Path
from apk_preservation import inventory
from patch_live_orchestration import BASE_SHA,LIVE,PREFIX,compare
base,rejected,candidate,folder=map(Path,sys.argv[1:]);folder.mkdir(parents=True,exist_ok=True)
if hashlib.sha256(rejected.read_bytes()).hexdigest()!='95fe765af584c353efea064c4af90785c671eef76d9ec574c2c4e80e90bbc648':raise ValueError('Wrong rejected 97e16a6 binary')
compare(base,candidate)
with zipfile.ZipFile(base) as a,zipfile.ZipFile(rejected) as b,zipfile.ZipFile(candidate) as c:
    before,bad,after=map(inventory,(a,b,c))
    changes=lambda x,y:sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
    functions={}
    for name in ('smart_ads.py','vast_live.py'):
        path=PREFIX+name;old=a.read(path).decode();new=b.read(path).decode()
        (folder/('rejected-'+name+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='working/'+name,tofile='97e16a6/'+name)))
        def defs(source):
            return {n.name:ast.dump(n) for n in ast.walk(ast.parse(source)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
        x,y=defs(old),defs(new);functions[name]=sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
    shared=['smart_ads.py','ads_vast.py','ads_regra.py','ao_vivo.py']
    shared_proof={n:{'working_sha256':before.get(PREFIX+n),'restored_sha256':after.get(PREFIX+n),'identical':before.get(PREFIX+n)==after.get(PREFIX+n)} for n in shared}
    for n,p in shared_proof.items():
        if not p['identical']:raise ValueError('Shared code not restored '+n)
report={'working_base_commit':'b9cf4f135ea1577553f7cc51d64329860192d9be','working_base_sha256':BASE_SHA,
        'rejected_commit':'97e16a6a070ad9c704c560ef084d8445023cdadd',
        'rejected_vs_working_changed_entries':changes(before,bad),
        'rejected_vs_working_changed_functions':functions,
        'candidate_vs_working_changed_entries':changes(before,after),
        'candidate_vs_rejected_changed_entries':changes(bad,after),'shared_restoration_proof':shared_proof,
        'identified_behavioral_changes':[
            '97e16a6 inserted imports/monitor_event guards BEFORE original _em_vast guards in onPlayBackStarted, onAVStarted, onPlay, onPlayBackStopped and onPlayBackEnded. Every stream including VOD/AdMob became dependent on live_reopen importing/returning successfully; no local try covered those injected imports.',
            'The injected guards may return before original session increment/decision/cleanup and assign shared _ultima_sessao. These are ad-decision lifecycle changes, even with the pixel sender untouched.',
            '97e16a6 conditionally replaced original _ciclo_vast 18-second keyed return policy using _live_reopen_window_handled and a new token; a consumed token accepted later AV callbacks until another Started. Reverted entirely.',
            '97e16a6 imported and called capture BEFORE vast.exibir without an exception boundary; capture/import failures could prevent original ad requesting. Isolated here so original exibir executes even on capture/import failure.',
            'No modification of parser, request URL/configuration, Wrapper/InLine, creative selector, impression/complete sender or reproduzir_live existed in 97e16a6; their indirect execution could be affected by the guards above.',
            'No device trace supplied for the reported failure: these are exact source changes and reproducible failure paths, NOT a claimed proven unique on-device root cause.'
        ],
        'restoration':'Use working APK as binary base; smart_ads/ads_vast/ads_regra/ao_vivo restored byte-for-byte. No live_reopen module or shared monitor hooks shipped. Only live wrapper additions plus new live_return.py; original monitor _em_vast and original keyed 18s return behavior unchanged.'}
(folder/'ad-behavior-comparison.json').write_text(json.dumps(report,indent=2)+'\n')
print('::notice title=Exact ad restoration comparison::'+json.dumps(report))
