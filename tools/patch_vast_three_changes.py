#!/usr/bin/env python3
"""Only frequency/live eligibility/tracking on the exact recovered 45992589750.

Read original binary directly; no historical overlays or later patch imports.
"""
import argparse
import ast
import hashlib
import json
import zipfile
import difflib
from pathlib import Path
from apk_preservation import inventory, SIGNATURE

ROOT = Path(__file__).resolve().parent.parent
BASE_SHA = 'f6ecfb6059bd1afbfadb9bd81065f45887781c1223e2d85b3bf19f748c7f44c6'
PREFIX = 'assets/addons/service.smarted.bootstrap/'
ALLOWED = {PREFIX + n for n in ('ads_regra.py', 'smart_ads.py', 'ads_vast.py')}
HELPERS = (ROOT/'android-build/vast-three-changes/tracking_helpers.py').read_text()
RESERVATION = '''def reservar_tentativa(chave):
    """Called under the existing opportunity lock, once per content opening."""
    dados = _ler()
    dados['conteudo'] = chave
    dados['tentativa'] = chave
    return _gravar(dados)
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def functions(source):
    return {n.name: n for n in ast.parse(source).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def replace_span(source, node, updated):
    old = ast.get_source_segment(source, node)
    lines = source.splitlines(keepends=True)
    start = sum(len(x) for x in lines[:node.lineno-1]) + node.col_offset
    assert source[start:start+len(old)] == old
    return source[:start] + updated + source[start+len(old):]


def exact(text, old, new, count=1):
    if text.count(old) != count:
        raise ValueError('Unknown recovered contract: ' + old[:100])
    return text.replace(old, new, count)


def invariant(before, after, allowed_functions, allowed_constants=()):
    def stable(source):
        values=[]
        for node in ast.parse(source).body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and (node.name in allowed_functions or node.name.startswith('_vast_tracking_') or node.name == 'reservar_tentativa'):
                continue
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in allowed_constants for t in node.targets):
                continue
            values.append(ast.dump(node))
        return values
    if stable(before) != stable(after):
        raise ValueError('Change outside the three authorized ad adjustments')
    compile(after, '<vast-three-changes>', 'exec')


def patch_rules(source):
    original = source
    node = functions(source)['pode_anunciar']
    old = ast.get_source_segment(source, node)
    # Remove ONLY the two cooldown branches. Existing content/attempt guards stay.
    lines = old.splitlines(keepends=True)
    parsed = ast.parse(old).body[0]
    branches = [n for n in ast.walk(parsed) if isinstance(n, ast.If) and 'agora - quando < INTERVALO' in ast.unparse(n.test)]
    if len(branches) != 2:
        raise ValueError('Expected the two recovered cooldown checks')
    for branch in sorted(branches, key=lambda n:n.lineno, reverse=True):
        del lines[branch.lineno-1:branch.end_lineno]
    new = ''.join(lines)
    # No metadata must not become periodic polling after removing the cooldown.
    anchor = "    if _sem_metadados(chave):\n"
    new = exact(new, anchor, "    if _sem_metadados(chave):\n        if 'tentativa' in dados and dados.get('conteudo') == chave:\n            return (False, 'esta abertura ja tentou o anuncio')\n")
    source = replace_span(source, node, new)
    assignments=[n for n in ast.parse(source).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='INTERVALO' for t in n.targets)]
    if len(assignments)!=1 or ast.literal_eval(assignments[0].value)!=120:
        raise ValueError('Not the recovered 120-second rule')
    source=replace_span(source,assignments[0],'INTERVALO = 0')
    source+='\n\n'+RESERVATION
    invariant(original, source, {'pode_anunciar'}, {'INTERVALO'})
    return source


def patch_smart(source):
    original=source
    node=functions(source)['mostrar_preroll']
    text=ast.get_source_segment(source,node)
    text=exact(text, "elif sessao is not None and sessao == globals().get('_ultima_sessao'):",
               "elif sessao is not None and sessao == globals().get('_ultima_sessao') and chave == globals().get('_ultimo_caminho_preroll'):")
    anchor='        disparou = (disparar or tocar_anuncio_com_aviso)(ATIVIDADE_PREROLL, log)'
    text=exact(text,anchor,"        if not forcar:\n            ads_regra.reservar_tentativa(chave)\n"+anchor)
    source=replace_span(source,node,text)
    invariant(original,source,{'mostrar_preroll'})
    # Entire native monitor, dispatch, routing, return and VIP code stay exact.
    return source


def patch_vast(source):
    original=source
    node=functions(source)['exibir']
    text=ast.get_source_segment(source,node)
    text=exact(text,'    baixar_tag = baixar_tag or baixar','    baixar_tag = baixar_tag or baixar\n    documentos_tracking = []')
    text=exact(text,'\n    anuncio = escolher_anuncio(dados, altura_tela)','\n    documentos_tracking.append((tag, dados))\n    anuncio = escolher_anuncio(dados, altura_tela)')
    text=exact(text,'\n        anuncio = escolher_anuncio(dados, altura_tela)','\n        documentos_tracking.append((alvo, dados))\n        anuncio = escolher_anuncio(dados, altura_tela)')
    text=exact(text,'    recibo = reproduzir(anuncio,', '    anuncio = _vast_tracking_metadata(anuncio, documentos_tracking)\n    recibo = reproduzir(anuncio,')
    source=replace_span(source,node,text)
    node=functions(source)['reproduzir']
    text=ast.get_source_segment(source,node)
    replacements=[
        ("        _disparar_eventos([url.replace('[ERRORCODE]', '405') for url in urls])", "        _vast_tracking_send(anuncio, 'error', urls, error_code=405)"),
        ("    _disparar_eventos(anuncio.get('impressao') or [])", "    _vast_tracking_send(anuncio, 'impression', anuncio.get('impressao') or [])"),
        ("    _disparar_eventos(events.get('start') or [])", "    _vast_tracking_send(anuncio, 'start', events.get('start') or [])\n    _vast_tracking_send(anuncio, 'creativeView', events.get('creativeView') or [])"),
        ("                    _disparar_eventos(events.get(name) or [])", "                    _vast_tracking_send(anuncio, name, events.get(name) or [], position=position)"),
        ("        _disparar_eventos(events.get('skip') or [])", "        _vast_tracking_send(anuncio, 'skip', events.get('skip') or [], position=last_position)"),
        ("        position, duration = _posicao_e_duracao()", "        position, duration = _posicao_e_duracao()\n        _vast_tracking_progress(anuncio, position, duration or anuncio.get('duracao') or 0)"),
    ]
    for a,b in replacements:text=exact(text,a,b)
    # A native Ended callback may arrive before unobserved quartiles. Never
    # fabricate them for accounting; the original progress loop fires observed ones.
    old="""        for name in ('firstQuartile', 'midpoint', 'thirdQuartile', 'complete'):
            if name not in fired:
                _disparar_eventos(events.get(name) or [])
                fired.add(name)"""
    new="""        if 'complete' not in fired:
            _vast_tracking_send(anuncio, 'complete', events.get('complete') or [], position=last_position)
            fired.add('complete')"""
    text=exact(text,old,new)
    source=replace_span(source,node,text)
    source+='\n\n'+HELPERS
    invariant(original,source,{'exibir','reproduzir'})
    # Playback AST comparison strips ONLY tracking sends/progress and the original
    # completion tracking loop. All native decisions/sleeps/watchdogs stay exact.
    if player_control(original)!=player_control(source):
        raise ValueError('Tracking changed original playback/control flow')
    return source


def player_control(source):
    import copy
    node=copy.deepcopy(functions(source)['reproduzir'])
    class Strip(ast.NodeTransformer):
        def visit_Expr(self,n):
            if isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id in ('_disparar_eventos','_vast_tracking_send','_vast_tracking_progress'):
                return None
            return self.generic_visit(n)
        def visit_If(self,n):
            # Only normalize the original synthetic final quartiles vs corrected
            # complete-only accounting; preserve the completion reason condition.
            if ast.unparse(n.test)=="reason == 'concluido'":
                n.body=[ast.Pass()]
                n.orelse=[self.visit(x) for x in n.orelse]
                return n
            self.generic_visit(n)
            if not n.body:n.body=[ast.Pass()]
            return n
        def visit_FunctionDef(self,n):
            self.generic_visit(n)
            if not n.body:n.body=[ast.Pass()]
            return n
    return ast.dump(Strip().visit(node))


PATCHES={'ads_regra.py':patch_rules,'smart_ads.py':patch_smart,'ads_vast.py':patch_vast}


def compare(base,output,folder=None):
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output) as b:
        before,after=inventory(a),inventory(b)
        changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
        if set(changed)!=ALLOWED:raise ValueError('Forbidden APK changes: '+repr(changed))
        for name,patch in PATCHES.items():
            if b.read(PREFIX+name).decode()!=patch(a.read(PREFIX+name).decode()):raise ValueError('Unreviewed ad payload')
        rows=[dict(path=k,before_sha256=before.get(k),after_sha256=after.get(k),identical=before.get(k)==after.get(k)) for k in sorted(before.keys()|after.keys())]
    if folder:(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n')
    return dict(base_build=45992589750,base_sha256=BASE_SHA,changed=changed,preserved_entries=sum(r['identical'] for r in rows),
                wrapper_inline_selection_tag_transport_macros_watchdogs_resume_identical=True,
                dex_libraries_admob_vip_manifest_skin_startup_brazuca_identical=True,
                playback_control_ast_identical=True,frequency='one-attempt-per-real-content-opening-no-time-cooldown',
                live_channels='same-original-monitor-and-VAST-route; new channel eligible without cooldown or same-session veto')


def build(base,output,folder):
    data=base.read_bytes()
    if sha(data)!=BASE_SHA:raise ValueError('Wrong recovered base')
    folder.mkdir(parents=True,exist_ok=True);output.parent.mkdir(parents=True,exist_ok=True)
    backup=folder/'reference-original.apk'
    if not backup.exists():backup.write_bytes(data);backup.chmod(0o444)
    if sha(backup.read_bytes())!=BASE_SHA:raise ValueError('Wrong original backup')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            raw=a.read(info.filename)
            if info.filename in ALLOWED:
                name=Path(info.filename).name;old=raw.decode();new=PATCHES[name](old);raw=new.encode()
                (folder/name).write_bytes(raw)
                (folder/(name+'.diff')).write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='45992589750/'+name,tofile='three-authorized-changes/'+name)))
            b.writestr(info,raw)
    report=compare(base,output,folder);report['original_backup_sha256']=sha(backup.read_bytes())
    (folder/'source-preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    print('::notice title=VAST three changes source audit::'+json.dumps(report))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('output',type=Path);p.add_argument('--folder',type=Path,required=True);a=p.parse_args();build(a.base,a.output,a.folder)
