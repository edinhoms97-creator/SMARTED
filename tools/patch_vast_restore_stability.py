#!/usr/bin/env python3
"""Selective restoration FROM b9cf4f1 binary, never from lifecycle candidate.
Original playback/parser/tracking/rules preserved. Only exception cleanup,
temporary VOD request pause, and independently evidenced cd79319 live return.
"""
import argparse,ast,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE
from patch_live_orchestration import transform as live_return_only,HELPER
BASE_SHA='fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e'
PREFIX='assets/addons/service.smarted.bootstrap/'
BASE_COMMIT='b9cf4f135ea1577553f7cc51d64329860192d9be'
def sha(data):return hashlib.sha256(data).hexdigest()
def exact(s,a,b):
    if s.count(a)!=1:raise ValueError('Unknown restored source anchor '+a[:100])
    return s.replace(a,b,1)
def edit(s,name,fn):
    n=next(n for n in ast.walk(ast.parse(s)) if isinstance(n,ast.FunctionDef) and n.name==name)
    old=ast.get_source_segment(s,n);start=sum(map(len,s.splitlines(True)[:n.lineno-1]))+n.col_offset
    return s[:start]+fn(old)+s[start+len(old):]
def smart(s):
    # Preserve dispatch, reservation/registration, dedupe, five callbacks and
    # original keyed return window. No new monitor, lock, token or worker.
    def dispatch(t):
        line="                threading.Thread(target=self._ciclo_vast, args=(atividade, log, caminho_atual), name='smarted-vast-preroll', daemon=True).start()"
        return exact(t,line,"                try:\n    "+line+"\n                except Exception:\n                    self._em_vast = False\n                    return False")
    s=edit(s,'_disparar',dispatch)
    def cycle(t):
        return exact(t,"            finally:\n                if disparou:\n                    self._volta_vast_chave = _normalizar_caminho_chave(caminho_inicial)\n                    self._ate_ignorar_volta_vast = time.monotonic() + 18.0\n                self._em_vast = False", "            except Exception:\n                ads_regra.cancelar_anuncio()\n                raise\n            finally:\n                try:\n                    if disparou:\n                        self._volta_vast_chave = _normalizar_caminho_chave(caminho_inicial)\n                        self._ate_ignorar_volta_vast = time.monotonic() + 18.0\n                finally:\n                    self._em_vast = False")
    return edit(s,'_ciclo_vast',cycle)
def vod_gate(s):
    def gate(t):
        a=t.index('    receipt = exibir(');tail=t[a:]
        pre='''    # Hold only this VOD while the ORIGINAL request/play/recovery resolves.
    # Preserve the captured pause state for original restoration. No new
    # no-fill/error policy: undo our pause only on that same original stream.
    paused_by_request = False
    if estado and not estado.get('ao_vivo') and not estado.get('smarted_estava_pausado'):
        xbmc.Player().pause()
        paused_by_request = True
    try:
'''
        final='''
    finally:
        if paused_by_request:
            try:
                if _player_tocando_video() and _arquivo_atual() == estado.get('caminho') and xbmc.getCondVisibility('Player.Paused'):
                    xbmc.Player().pause()
            except Exception:
                pass
'''
        return t[:a]+pre+''.join('    '+line if line.strip() else line for line in tail.splitlines(True))+final
    return edit(s,'exibir_e_devolver',gate)
PATCHES={'smart_ads.py':smart,'ads_vast.py':vod_gate,'vast_live.py':live_return_only}
def assert_scope(before,after,name):
    allowed={'smart_ads.py':{'_disparar','_ciclo_vast'},'ads_vast.py':{'exibir_e_devolver'},'vast_live.py':{'exibir_e_devolver_live'}}[name]
    def stable(src):
        tree=ast.parse(src)
        def strip(nodes):
            result=[]
            for n in nodes:
                if isinstance(n,ast.FunctionDef) and n.name in allowed:continue
                if isinstance(n,ast.ClassDef):n.body=strip(n.body)
                result.append(n)
            return result
        tree.body=strip(tree.body);return ast.dump(tree)
    if stable(before)!=stable(after):raise ValueError('Unrelated implementation changed: '+name)
    compile(after,'<restored-'+name+'>','exec')
def compare(base,out,folder=None):
    if sha(Path(base).read_bytes())!=BASE_SHA:raise ValueError('Only known pre-regression base accepted')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out) as b:
        old,new=inventory(a),inventory(b);changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        if changed!=sorted([PREFIX+n for n in (*PATCHES,'live_return.py')]):raise ValueError('Forbidden binary changes '+repr(changed))
        for name,transform in PATCHES.items():
            before=a.read(PREFIX+name).decode();after=b.read(PREFIX+name).decode()
            if after!=transform(before):raise ValueError('Unexpected source '+name)
            assert_scope(before,after,name)
        if b.read(PREFIX+'live_return.py')!=HELPER.read_bytes():raise ValueError('Unreviewed live return')
        if any(PREFIX+n in new for n in ('vast_lifecycle.py','live_reopen.py')):raise ValueError('Rejected engine dependency present')
        rows=[dict(path=k,before_sha256=old.get(k),after_sha256=new.get(k),identical=old.get(k)==new.get(k)) for k in sorted(old.keys()|new.keys())]
        proof={n:dict(base_sha256=old[PREFIX+n],restored_sha256=new[PREFIX+n],identical=old[PREFIX+n]==new[PREFIX+n]) for n in ('ads_regra.py','ao_vivo.py','service.py','default.py')}
    report=dict(base_commit=BASE_COMMIT,base_sha256=BASE_SHA,apk_sha256=sha(Path(out).read_bytes()),changed=changed,preserved_entries=sum(r['identical'] for r in rows),protected=proof,
                original_vod_and_live_playback_parser_tracking_sender_macros_constants_preserved=True,
                original_admob_dispatch_and_five_monitor_callbacks_preserved=True,original_frequency_and_error_policy_preserved=True,
                lifecycle_module_absent=True,live_return_source_commit='cd79319d50581237db7629160b719a8317c3a9f8')
    if folder:
        folder=Path(folder);(folder/'preservation.json').write_text(json.dumps(report,indent=2)+'\n');(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n')
    return report
def build(base,out,folder):
    base,out,folder=map(Path,(base,out,folder));folder.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Refuse compromised/latest APK as base')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename);name=info.filename.removeprefix(PREFIX)
            if info.filename.startswith(PREFIX) and name in PATCHES:
                old=data.decode();new=PATCHES[name](old);assert_scope(old,new,name);data=new.encode()
                (folder/(name+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile=BASE_COMMIT+'/'+name,tofile='selective-restore/'+name)))
            b.writestr(info,data)
        b.writestr(PREFIX+'live_return.py',HELPER.read_bytes())
    print('::notice title=Selective restore preservation::'+json.dumps(compare(base,out,folder)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('--folder',required=True);a=p.parse_args();build(a.base,a.output,a.folder)
