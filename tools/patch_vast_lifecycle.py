#!/usr/bin/env python3
"""Targeted lifecycle repair on exact last delivered APK; no other overlay."""
import argparse,ast,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE
BASE_SHA='d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c'
PREFIX='assets/addons/service.smarted.bootstrap/'
NEW=PREFIX+'vast_lifecycle.py'

def sha(b):return hashlib.sha256(b).hexdigest()
def exact(s,a,b):
    if s.count(a)!=1:raise ValueError('Unrecognized lifecycle anchor '+a[:100])
    return s.replace(a,b,1)
def edit(source,name,transform,cls=None):
    nodes=ast.parse(source).body
    if cls:nodes=next(n for n in nodes if isinstance(n,ast.ClassDef) and n.name==cls).body
    n=next(n for n in nodes if isinstance(n,ast.FunctionDef) and n.name==name)
    old=ast.get_source_segment(source,n);new=transform(old)
    lines=source.splitlines(True);start=sum(map(len,lines[:n.lineno-1]))+n.col_offset
    return source[:start]+new+source[start+len(old):]

def smart(source):
    before=source
    def dispatch(text):
        a=text.index('        if usar_vast():');b=text.index('        retomada = self._retomada()',a)
        return text[:a]+'''        if usar_vast():
            from vast_lifecycle import launch
            return launch(self, globals(), atividade, log, self._caminho() or self.ultimo_caminho or '')
'''+text[b:]
    source=edit(source,'_disparar',dispatch,'MonitorPreRoll')
    source=edit(source,'_ciclo_vast',lambda s:'''def _ciclo_vast(self, atividade, log, caminho_inicial=''):
        from vast_lifecycle import launch
        return launch(self, globals(), atividade, log, caminho_inicial)
'''.rstrip(),'MonitorPreRoll')
    source=edit(source,'mostrar_preroll',lambda s:exact(s,'        if disparou and not forcar:', '        if disparou and not forcar and not (usar_vast() and disparar is not None):') if '        if disparou and not forcar:' in s else exact(s,'        if disparou and (not forcar):','        if disparou and (not forcar) and not (usar_vast() and disparar is not None):'))
    # Keep return dedupe, but consume its matching operation once instead of
    # accepting an arbitrary number of callbacks throughout 18 seconds.
    source=edit(source,'_talvez_mostrar',lambda s:exact(s,"                    if not self._volta_vast_chave:\n                        self._ate_ignorar_volta_vast = 0.0", "                    self._ate_ignorar_volta_vast = 0.0\n                    self._volta_vast_chave = ''\n                    globals()['_ultimo_caminho_preroll'] = _chave_conteudo(caminho)"),'MonitorPreRoll')
    source=edit(source,'iniciar_monitor',lambda s:exact(s,'        _monitor = MonitorPreRoll(log, intervalo)', "        _monitor = MonitorPreRoll(log, intervalo)\n        if usar_vast():\n            from vast_lifecycle import initialize\n            initialize(_monitor, ads_regra, log)"))
    assert_others(before,source,{'_disparar','_ciclo_vast','mostrar_preroll','_talvez_mostrar','iniciar_monitor'})
    # No AdMob dispatch modifications: exact suffix after original VAST branch.
    old=next(n for n in ast.walk(ast.parse(before)) if isinstance(n,ast.FunctionDef) and n.name=='_disparar')
    new=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.FunctionDef) and n.name=='_disparar')
    if ast.dump(ast.Module(body=old.body[1:],type_ignores=[]))!=ast.dump(ast.Module(body=new.body[1:],type_ignores=[])):raise ValueError('AdMob branch changed')
    return source

def assert_others(before,after,allowed):
    # Compare top-level definitions, and individual monitor methods. AST edits
    # outside the explicitly listed VAST lifecycle functions are forbidden.
    def stable(src):
        tree=ast.parse(src)
        for n in tree.body:
            if isinstance(n,ast.ClassDef) and n.name=='MonitorPreRoll':n.body=[x for x in n.body if not(isinstance(x,ast.FunctionDef) and x.name in allowed)]
        tree.body=[n for n in tree.body if not(isinstance(n,ast.FunctionDef) and n.name in allowed)]
        return ast.dump(tree)
    if stable(before)!=stable(after):raise ValueError('Forbidden unrelated source changes')
    compile(after,'<lifecycle-only>','exec')

def playback(text):
    text=exact(text,'    dormir = dormir or time.sleep', '    dormir = dormir or (lambda seconds: xbmc.sleep(max(1, int(seconds * 1000))))')
    text=exact(text,'    anterior = anterior or _arquivo_atual()', "    anterior = anterior or _arquivo_atual()\n    from vast_live import _matches\n    from vast_lifecycle import started\n    expected = anuncio['url']")
    text=exact(text,'        active = False','        active = False\n        owned = False')
    text=exact(text,'        def onPlayBackEnded(self):', '''        def onAVStarted(self):
            if _player_tocando_video() and _matches(_arquivo_atual(), expected):
                self.owned = True

        def onPlayBackEnded(self):''')
    text=exact(text,'            if self.active:\n                self.ended = True', "            if self.active and self.owned and not _player_tocando_video() and (not _arquivo_atual() or _matches(_arquivo_atual(), expected)):\n                self.ended = True")
    text=exact(text,'            if self.active:\n                self.stopped = True', '            if self.active and self.owned:\n                self.stopped = True')
    text=exact(text,"        if observer.stopped:\n            reason = 'pulado'", "        if observer.stopped:\n            reason = 'conteudo-substituido' if _arquivo_atual() and not _matches(_arquivo_atual(), expected) else 'pulado'")
    # Startup must observe this ad, not a channel/VOD still playing. Keep the
    # original 10s startup bound; no impression until native AVStarted.
    a=text.index('    if not _aguardar_anuncio_tocar(');b=text.index('    observer.active = True',a)
    text=text[:a]+'''    deadline = _agora() + ESPERA_INICIO
    while _agora() < deadline and not observer.owned and not observer.failed:
        dormir(.1)
    if not observer.owned:
        error()
        return {'exibido': False, 'motivo': 'erro-player' if observer.failed else 'nao-iniciou', 'precisa_restaurar': True, 'url_anuncio': anuncio['url']}
'''+text[b:]
    text=exact(text,'    observer.active = True','    observer.active = True\n    started()')
    text=exact(text,'    reason = \'interrompido\'','    reason = \'interrompido\'\n    missing_at = None')
    a=text.index('        if not _player_tocando_video():');b=text.index('        now = _agora()',a)
    text=text[:a]+'''        if not _player_tocando_video():
            dormir(.1)
            if observer.ended:
                reason = 'concluido'
                break
            if observer.stopped or observer.failed:
                reason = 'pulado' if observer.stopped else 'erro-player'
                break
            missing_at = _agora() if missing_at is None else missing_at
            if _agora() - missing_at >= min(float(TEMPO_TRAVAMENTO_ANUNCIO), float(tempo_maximo)):
                reason = 'falha-callback'
                break
            continue
        missing_at = None
        if not _matches(_arquivo_atual(), expected):
            reason = 'conteudo-substituido'
            break
'''+text[b:]
    for name in ('onAVStarted', 'onPlayBackEnded', 'onPlayBackStopped', 'onPlayBackError'):
        marker='        def '+name+'(self):'
        text=exact(text,marker,marker+'\n            from vast_lifecycle import emit\n            emit("callback", name='+repr(name)+', active=self.active)')
    # Guaranteed observer disposal, INCLUDING early return and sender exceptions.
    a=text.index('    if not tocar(')
    tail=text[a:]
    text=text[:a]+'    try:\n'+''.join('    '+l if l.strip() else l for l in tail.splitlines(True))+'\n    finally:\n        observer.active = False'
    return text

def vast(source):
    before=source
    source=edit(source,'reproduzir',playback)
    source=edit(source,'exibir',lambda s:exact(s,'    anuncio = _vast_tracking_metadata(anuncio, documentos_tracking)', "    anuncio = _vast_tracking_metadata(anuncio, documentos_tracking)\n    from vast_lifecycle import remember_ad\n    remember_ad(anuncio['url'])"))
    # Wrap only orchestration for global one-attempt ownership/exception recovery.
    source=edit(source,'exibir_e_devolver',lambda s:exact(s,'def exibir_e_devolver(', 'def _lifecycle_original_exhibit('))
    source=edit(source,'_lifecycle_original_exhibit',lambda s:exact(s, "    if estado and (receipt.get('exibido')", "    if receipt.get('motivo') == 'conteudo-substituido':\n        return receipt\n    if estado and (receipt.get('exibido')"))
    source=edit(source,'restaurar',lambda s:exact(s,'def restaurar(', 'def _lifecycle_original_restore('))
    source+='''

def exibir_e_devolver(log=None, tag='', altura_tela=0, tempo_maximo=TEMPO_MAXIMO_ANUNCIO,
                     baixar_tag=None, tocar=None, dormir=None, estado=None):
    import sys
    from vast_lifecycle import guarded_exhibit
    return guarded_exhibit(sys.modules[__name__], _lifecycle_original_exhibit,
                           log=log, tag=tag, altura_tela=altura_tela, tempo_maximo=tempo_maximo,
                           baixar_tag=baixar_tag, tocar=tocar, dormir=dormir, estado=estado)


def restaurar(estado, log=None, espera=20, dormir=None, agora=None, url_anuncio=''):
    from vast_lifecycle import restore_once
    return restore_once(_lifecycle_original_restore, estado, log=log, espera=espera,
                        dormir=dormir, agora=agora, url_anuncio=url_anuncio)
'''
    # Network transport/headers/TLS/limits EXACT: add diagnostics only.
    def network(s):
        s=exact(s,'    if not url:', '    from vast_lifecycle import fetch_result\n    fetch_result("request")\n    if not url:')
        s=exact(s,'            chunks = []', '            fetch_result("response", status=getattr(response, "status", None))\n            chunks = []')
        s=exact(s,'                if _clock.monotonic() >= deadline:\n                    return None','                if _clock.monotonic() >= deadline:\n                    fetch_result("timeout")\n                    return None')
        s=exact(s,"                    return b''.join(chunks)", "                    fetch_result('response', status=getattr(response, 'status', None), bytes=size)\n                    return b''.join(chunks)")
        s=exact(s,'                if size > 2 * 1024 * 1024:\n                    return None', '                if size > 2 * 1024 * 1024:\n                    fetch_result("oversize")\n                    return None')
        s=exact(s,'    except Exception:\n        return None', '    except Exception as error:\n        fetch_result("timeout" if isinstance(error, TimeoutError) else ("http-error" if hasattr(error, "code") else "network-error"), exception=type(error).__name__, status=getattr(error, "code", None))\n        return None')
        return s
    source=edit(source,'baixar',network)
    # Instrument the existing parser branch without changing XML handling.
    source=edit(source,'exibir',lambda s:exact(s,'    if not anuncio:\n        if log:', '''    if not anuncio:
        from vast_lifecycle import fetch_result
        try:
            import xml.etree.ElementTree as ET
            ET.fromstring(sem_namespace(dados).strip())
            fetch_result('no-linear-creative')
        except Exception:
            fetch_result('parse-error')
        if log:'''))
    assert_others(before,source,{'reproduzir','exibir','baixar','exibir_e_devolver','restaurar','_lifecycle_original_exhibit','_lifecycle_original_restore'})
    # Restore function body is EXACT old code, only its name changes.
    def get(src,name):return ast.get_source_segment(src,next(n for n in ast.parse(src).body if isinstance(n,ast.FunctionDef) and n.name==name))
    if get(source,'_lifecycle_original_restore').replace('def _lifecycle_original_restore(', 'def restaurar(',1)!=get(before,'restaurar'):raise ValueError('VOD seek/restore changed')
    return source

def live(source):
    before=source
    source=exact(source,'                started = True', '                started = True\n                from vast_lifecycle import started as _native_started\n                _native_started()')
    source=exact(source,"            confirmed = False\n            try:\n                from live_return import reopen", "            confirmed = False\n            try:\n                from vast_lifecycle import note_restore\n                note_restore()\n                from live_return import reopen")
    for name in ('onAVStarted', 'onPlayBackEnded', 'onPlayBackStopped', 'onPlayBackError'):
        marker='        def '+name+'(self):'
        source=exact(source,marker,marker+'\n            from vast_lifecycle import emit\n            emit("callback", name='+repr(name)+', active=self.active)')
    assert_others(before,source,{'reproduzir_live','exibir_e_devolver_live'})
    return source

PATCHES={'smart_ads.py':smart,'ads_vast.py':vast,'vast_live.py':live}
def compare(base,out,folder=None):
    if sha(Path(base).read_bytes())!=BASE_SHA:raise ValueError('Wrong last-delivered binary')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out) as b:
        old,new=inventory(a),inventory(b);changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        if changed!=sorted([NEW,*[PREFIX+n for n in PATCHES]]):raise ValueError('Forbidden APK changes '+repr(changed))
        for n,f in PATCHES.items():
            if b.read(PREFIX+n).decode()!=f(a.read(PREFIX+n).decode()):raise ValueError('Unexpected source '+n)
        if b.read(NEW)!=Path('android-build/vast-lifecycle/vast_lifecycle.py').read_bytes():raise ValueError('Unexpected helper')
        rows=[dict(path=k,before_sha256=old.get(k),after_sha256=new.get(k),identical=old.get(k)==new.get(k)) for k in sorted(old.keys()|new.keys())]
    report={'base_commit':'cd79319d50581237db7629160b719a8317c3a9f8','base_sha256':BASE_SHA,'apk_sha256':sha(Path(out).read_bytes()),'changed':changed,
            'preserved_entries':sum(r['identical'] for r in rows),'rules_parser_tracking_macros_endpoints_live_return_admob_sdk_ui_manifest_untouched':True}
    if folder:
        folder=Path(folder);(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n');(folder/'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def build(base,out,folder):
    base,out,folder=map(Path,(base,out,folder));folder.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Only last-delivered binary accepted')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename);name=info.filename.removeprefix(PREFIX)
            if info.filename.startswith(PREFIX) and name in PATCHES:
                old=data.decode();new=PATCHES[name](old);data=new.encode()
                (folder/(name+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='last-delivered/'+name,tofile='lifecycle/'+name)))
            b.writestr(info,data)
        b.writestr(NEW,Path('android-build/vast-lifecycle/vast_lifecycle.py').read_bytes())
    print('::notice title=VAST lifecycle source preservation::'+json.dumps(compare(base,out,folder)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('--folder',required=True);a=p.parse_args();build(a.base,a.output,a.folder)
