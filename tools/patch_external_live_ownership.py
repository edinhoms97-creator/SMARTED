#!/usr/bin/env python3
"""Only external channel-image watcher ownership. NEVER patches VAST modules."""
import argparse,ast,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import SIGNATURE,inventory
BASE_SHA='d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c'
PREFIX='assets/addons/service.smarted.bootstrap/'
ONLY=PREFIX+'ao_vivo.py'
SOURCE_SHA='a4bed2804d3d3b9e74462e5cb19aa23b6451b02200e87ab4aa5a09ac607d2a9c'
HELPER = """# Ownership belongs only to the external image watcher, never to VAST.
import threading as _vigia_threading
_VIGIA_LOCK = _vigia_threading.RLock()
_VIGIA_ATUAL = None

class _SessaoVigia:
    def __init__(self, player, caminho):
        self.player = player
        self.caminho = caminho
        self.selo = _vigia_selo(player)
        self.cancelado = _vigia_threading.Event()
        self.abertura_pedida = False

def _vigia_selo(player):
    # Read-only original monitor indicators. No ad flags/globals are written.
    return (getattr(player, 'sessao', None),
            getattr(player, '_ate_ignorar_volta_vast', None),
            getattr(player, '_volta_vast_chave', None))

def _vigia_encerrar(vigia):
    global _VIGIA_ATUAL
    with _VIGIA_LOCK:
        vigia.cancelado.set()
        if _VIGIA_ATUAL is vigia:
            _VIGIA_ATUAL = None

def _vigia_novo(player, caminho):
    global _VIGIA_ATUAL
    if not caminho:
        try:
            caminho = player.getPlayingFile() or ''
        except Exception:
            caminho = ''
    with _VIGIA_LOCK:
        if _VIGIA_ATUAL is not None:
            _VIGIA_ATUAL.cancelado.set()
        vigia = _SessaoVigia(player, caminho)
        _VIGIA_ATUAL = vigia
        return vigia

def _vigia_valido_sem_lock(vigia):
    if vigia is None or vigia is not _VIGIA_ATUAL or vigia.cancelado.is_set():
        return False
    try:
        player = vigia.player
        valido = (not getattr(player, '_em_vast', False)
                  and _vigia_selo(player) == vigia.selo
                  and player.isPlayingVideo()
                  and player.getPlayingFile() == vigia.caminho)
    except Exception:
        valido = False
    if not valido:
        vigia.cancelado.set()  # permanent, even if the same URL plays again
    return bool(valido)

def _vigia_valido(vigia):
    with _VIGIA_LOCK:
        return _vigia_valido_sem_lock(vigia)

def _vigia_acao(vigia, acao):
    with _VIGIA_LOCK:
        if not _vigia_valido_sem_lock(vigia):
            return False
        return acao()

"""
def sha(b):return hashlib.sha256(b).hexdigest()
def change_function(source,name,fn):
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==name)
    old=ast.get_source_segment(source,node);start=sum(map(len,source.splitlines(True)[:node.lineno-1]))
    return source[:start]+fn(old)+source[start+len(old):]
def transform(source):
    if sha(source.encode())!=SOURCE_SHA:raise ValueError('Not exact cd79319 external watcher')
    def touch(t):
        t=t.replace('def _tocar_de_novo(caminho):','def _tocar_de_novo(caminho, _vigia=None):',1)
        anchor='    if not caminho:\n        return False'
        assert t.count(anchor)==1
        t=t.replace(anchor,'    if not caminho or (_vigia is not None and not _vigia_valido(_vigia)):\n        return False',1)
        line=next(line for line in t.splitlines() if "xbmc.executebuiltin('PlayMedia(" in line)
        t=t.replace(line,"        if _vigia is None:\n    "+line+"\n            return True\n        with _VIGIA_LOCK:\n            if not _vigia_valido_sem_lock(_vigia) or _vigia.abertura_pedida:\n                return False\n            _vigia.abertura_pedida = True\n    "+line,1)
        return t
    def watch(t):
        t=t.replace('espera=ESPERA_PADRAO):','espera=ESPERA_PADRAO, _vigia=None):',1)
        anchor="        try:\n            if not player.isPlayingVideo():\n                return 'ignorado'\n        except Exception:\n            return 'ignorado'"
        assert t.count(anchor)==1
        t=t.replace(anchor,"        if not _vigia_valido(vigia):\n            return 'ignorado'",1)
        t=t.replace('        time.sleep(PASSO)',"        if vigia.cancelado.wait(PASSO):\n            return 'ignorado'",1)
        anchor="    if log:\n        log('[AoVivo] canal sem imagem depois de"
        assert t.count(anchor)==1
        t=t.replace(anchor,"    if not _vigia_valido(vigia):\n        return 'ignorado'\n"+anchor,1)
        t=t.replace('    aplicar_fallback(log)\n    marcar_fallback(log)',"    _vigia_acao(vigia, lambda: aplicar_fallback(log))\n    _vigia_acao(vigia, lambda: marcar_fallback(log))",1)
        t=t.replace('    if _tocar_de_novo(caminho):','    if _tocar_de_novo(caminho, _vigia=vigia):',1)
        body=t.index("    caminho = caminho or ''")
        pre="    vigia = _vigia if _vigia is not None else _vigia_novo(player, caminho)\n    try:\n        if not _vigia_valido(vigia):\n            return 'ignorado'\n"
        return t[:body]+pre+''.join('    '+line if line.strip() else line for line in t[body:].splitlines(True))+"\n    finally:\n        _vigia_encerrar(vigia)"
    def start(t):
        t=t.replace('    import threading\n',"    import threading\n    vigia = _vigia_novo(player, caminho)\n",1)
        t=t.replace('            vigiar(player, caminho, log, espera)','            vigiar(player, caminho, log, espera, _vigia=vigia)',1)
        anchor="                    xbmc.LOGWARNING)"
        assert t.count(anchor)==1
        t=t.replace(anchor,anchor+'\n        finally:\n            _vigia_encerrar(vigia)',1)
        t=t.replace('    thread.start()','    try:\n        thread.start()\n    except Exception:\n        _vigia_encerrar(vigia)\n        raise',1)
        return t
    result=change_function(change_function(change_function(source,'_tocar_de_novo',touch),'vigiar',watch),'iniciar',start)
    result=result.replace('def _tocar_de_novo(',HELPER+'def _tocar_de_novo(',1)
    compile(result,'<external-watcher>','exec')
    before={n.name:ast.dump(n) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
    after={n.name:ast.dump(n) for n in ast.parse(result).body if isinstance(n,ast.FunctionDef)}
    for name in before:
        if name not in ('vigiar','iniciar','_tocar_de_novo') and before[name]!=after[name]:raise ValueError('Unrelated function changed '+name)
    return result

def compare(base,candidate,out):
    base,candidate,out=map(Path,(base,candidate,out));out.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Wrong user-selected reference')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate) as b:
        before,after=inventory(a),inventory(b)
        changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
        if changed!=[ONLY]:raise ValueError('Delivery invalid: any change outside external watcher '+repr(changed))
        if b.read(ONLY).decode()!=transform(a.read(ONLY).decode()):raise ValueError('Unexpected external patch')
        protected={}
        for name in before:
            short=name.removeprefix(PREFIX)
            if name.startswith(PREFIX) and short.endswith('.py') and '/' not in short and (short.startswith(('ads_','vast_')) or short in ('smart_ads.py','live_return.py','ad_return.py')):
                protected[name]={'before_sha256':before[name],'after_sha256':after.get(name),'identical':before[name]==after.get(name)}
        if not all(x['identical'] for x in protected.values()):raise ValueError('INVALID: protected VAST changed')
        diff=''.join(difflib.unified_diff(a.read(ONLY).decode().splitlines(True),b.read(ONLY).decode().splitlines(True),fromfile='cd79319/ao_vivo.py',tofile='external-only/ao_vivo.py'))
    report={'reference_commit':'cd79319d50581237db7629160b719a8317c3a9f8','base_apk_sha256':BASE_SHA,'apk_sha256':sha(candidate.read_bytes()),'apk_bytes':candidate.stat().st_size,'changed':changed,'preserved_entries':sum(before.get(k)==after.get(k) for k in before.keys()|after.keys()),'protected':protected,'vast_implementation_byte_identical':True,'all_other_apk_entries_identical_except_signatures':True}
    (out/'preservation.json').write_text(json.dumps(report,indent=2)+'\n');(out/'ao_vivo.py.diff').write_text(diff)
    return report

def build(base,candidate,out):
    base,candidate,out=map(Path,(base,candidate,out));out.mkdir(parents=True,exist_ok=True);candidate.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Wrong reference')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(candidate,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename)
            if info.filename==ONLY:data=transform(data.decode()).encode()
            b.writestr(info,data)
    print('::notice title=External only preservation::'+json.dumps(compare(base,candidate,out)))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('candidate');p.add_argument('out');a=p.parse_args();build(a.base,a.candidate,a.out)
