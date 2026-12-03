#!/usr/bin/env python3
"""Pinned recovered APK -> live callback candidate. No rejected watchdog patch."""
import argparse,ast,copy,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE
BASE_SHA='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
PREFIX='assets/addons/service.smarted.bootstrap/'
ENTRY=PREFIX+'ads_vast.py'
HELPER=PREFIX+'vast_live.py'
SOURCE_SHA='25e9d4b35c8116635b59e7cbdbeff400364aacf58fac8b544a87d30fb4263776'
ROUTE="""    if estado and estado.get('ao_vivo'):
        import sys
        from vast_live import exibir_e_devolver_live
        return exibir_e_devolver_live(sys.modules[__name__], estado, log=log, tag=tag,
                                     altura_tela=altura_tela, tempo_maximo=tempo_maximo,
                                     baixar_tag=baixar_tag, tocar=tocar, dormir=dormir)
"""


def sha(data):return hashlib.sha256(data).hexdigest()


def transform(source):
    tree=ast.parse(source);lines=source.splitlines(True)
    nodes={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
    exibir=nodes['exibir'];route=nodes['exibir_e_devolver']
    pos=sum(map(len,lines[:route.lineno-1]));end=sum(map(len,lines[:route.end_lineno]))
    text=source[pos:end];anchor='    receipt = exibir('
    if text.count(anchor)!=1:raise ValueError('Unknown restore route')
    text=text.replace(anchor,ROUTE+anchor)
    source=source[:pos]+text+source[end:]
    # Restore route is after exibir: original coordinates for exibir are intact.
    pos=sum(map(len,lines[:exibir.lineno-1]));end=sum(map(len,lines[:exibir.end_lineno]))
    text=source[pos:end];header_end=text.index('):')
    text=text[:header_end]+', _reproduzir_live=None'+text[header_end:]
    parsed=ast.parse(text).body[0]
    receipt=next(n for n in parsed.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='recibo' for t in n.targets))
    parts=text.splitlines(True);a=sum(map(len,parts[:receipt.lineno-1]));b=sum(map(len,parts[:receipt.end_lineno]))
    original=text[a:b]
    replacement='    if _reproduzir_live is None:\n'+''.join('    '+line for line in original.splitlines(True))
    replacement+='    else:\n'+''.join('    '+line for line in original.replace('recibo = reproduzir(', 'recibo = _reproduzir_live(',1).splitlines(True))
    text=text[:a]+replacement+text[b:];source=source[:pos]+text+source[end:]
    verify_vod_ast(ast.parse(''.join(lines)),ast.parse(source))
    compile(source,'<live-callback-candidate>','exec')
    return source


def verify_vod_ast(before,after):
    # Remove ONLY live dispatch and optional callback selection. Everything else,
    # including original reproduzir/restore/tracking/constants/imports, must match.
    restored=copy.deepcopy(after)
    exibir=next(n for n in restored.body if isinstance(n,ast.FunctionDef) and n.name=='exibir')
    if exibir.args.args[-1].arg!='_reproduzir_live':raise ValueError('Bad optional selector')
    exibir.args.args.pop();exibir.args.defaults.pop()
    choice=next(n for n in exibir.body if isinstance(n,ast.If) and ast.unparse(n.test)=='_reproduzir_live is None')
    exibir.body[exibir.body.index(choice):exibir.body.index(choice)+1]=choice.body
    route=next(n for n in restored.body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver')
    guard=next(n for n in route.body if isinstance(n,ast.If) and ast.unparse(n.test)=="estado and estado.get('ao_vivo')")
    route.body.remove(guard)
    if ast.dump(before)!=ast.dump(restored):raise ValueError('Change outside live-only dispatch / VOD baseline changed')


def compare(base,candidate,folder=None):
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
        if sha(Path(base).read_bytes())!=BASE_SHA:raise ValueError('Wrong recovered baseline')
        old,new=inventory(a),inventory(b)
        changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        if changed!=sorted([ENTRY,HELPER]):raise ValueError('Forbidden APK changes: '+repr(changed))
        if sha(a.read(ENTRY))!=SOURCE_SHA:raise ValueError('Unknown VAST source')
        if b.read(ENTRY)!=transform(a.read(ENTRY).decode()).encode():raise ValueError('Unexpected VAST changes')
        if b.read(HELPER)!=Path('android-build/live-callback/vast_live.py').read_bytes():raise ValueError('Unexpected live helper')
        rows=[{'path':k,'before_sha256':old.get(k),'after_sha256':new.get(k),'identical':old.get(k)==new.get(k)} for k in sorted(old.keys()|new.keys())]
    r={'base_build':46466727859,'base_sha256':BASE_SHA,'changed':changed,'preserved_entries':sum(x['identical'] for x in rows),
       'vod_original_ast_preserved':True,'original_reproduzir_and_restaurar_unchanged':True,
       'tracking_parser_sender_urls_frequency_unchanged':True,'smart_ads_ao_vivo_watchdogs_byte_identical':True,
       'native_player_dex_skin_manifest_resources_byte_identical':True,'apk_sha256':sha(Path(candidate).read_bytes())}
    if folder:
        folder=Path(folder);(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n');(folder/'preservation.json').write_text(json.dumps(r,indent=2)+'\n')
    return r


def build(base,output,folder):
    base,output,folder=map(Path,(base,output,folder));folder.mkdir(parents=True,exist_ok=True);output.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Only recovered perfect-VOD APK accepted')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output,'w') as b:
        if sha(a.read(ENTRY))!=SOURCE_SHA:raise ValueError('Original source mismatch')
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename)
            if info.filename==ENTRY:
                original=data.decode();updated=transform(original);data=updated.encode()
                (folder/'ads_vast.py.diff').write_text(''.join(difflib.unified_diff(original.splitlines(True),updated.splitlines(True),fromfile='recovered/ads_vast.py',tofile='live-callback/ads_vast.py')))
            b.writestr(info,data)
        b.writestr(HELPER,Path('android-build/live-callback/vast_live.py').read_bytes())
    r=compare(base,output,folder);print('::notice title=Live callback source preservation::'+json.dumps(r))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('--folder',required=True);a=p.parse_args();build(a.base,a.output,a.folder)
