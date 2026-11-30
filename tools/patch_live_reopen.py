#!/usr/bin/env python3
"""Only completed-live channel reopen, pinned to user's working VAST APK."""
import argparse,ast,copy,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE
BASE_SHA='fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e'
PREFIX='assets/addons/service.smarted.bootstrap/'
LIVE=PREFIX+'vast_live.py';MONITOR=PREFIX+'smart_ads.py';NEW=PREFIX+'live_reopen.py'
BASE_HELPER=Path('android-build/live-callback/vast_live.py')

def sha(data):return hashlib.sha256(data).hexdigest()

def replace_function(source,node,updated):
    lines=source.splitlines(True);start=sum(map(len,lines[:node.lineno-1]));end=sum(map(len,lines[:node.end_lineno]))
    return source[:start]+updated+source[end:]

def live_transform(source):
    if source!=BASE_HELPER.read_text():raise ValueError('Unexpected working live VAST source')
    node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='exibir_e_devolver_live')
    text=''.join(source.splitlines(True)[node.lineno-1:node.end_lineno])
    text=text.replace('    try:\n        def play', '    try:\n        from live_reopen import capture, reopen\n        channel = capture(estado, log=log)\n        def play',1)
    anchor='        # Never clobber an unrelated user-selected stream.'
    insertion="""        if receipt.get('motivo') == 'concluido' and receipt.get('live_native_end_confirmed'):
            confirmed = reopen(channel, receipt.get('url_anuncio', ''), log=log,
                               dormir=dormir, agora=vast._agora)
            receipt['conteudo_devolvido'] = confirmed
            receipt['retomada_confirmada'] = confirmed
            receipt['live_fresh_reopen'] = True
            receipt['live_fresh_reopen_confirmed'] = confirmed
            return receipt
"""
    if text.count(anchor)!=1:raise ValueError('Unknown channel return section')
    text=text.replace(anchor,insertion+anchor,1)
    result=replace_function(source,node,text)
    before=ast.parse(source);after=ast.parse(result)
    # Exact original VAST playback function, callback classes, tracking, timers,
    # imports, constants and all other helpers remain byte-for-byte equal.
    for a,b in zip(before.body,after.body):
        if isinstance(a,ast.FunctionDef) and a.name=='exibir_e_devolver_live':continue
        if ast.get_source_segment(source,a)!=ast.get_source_segment(result,b):raise ValueError('VAST execution changed')
    compile(result,'<live-reopen-wrapper>','exec');return result

def monitor_transform(source):
    before=ast.parse(source);tree=copy.deepcopy(before)
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='MonitorPreRoll')
    events={'onPlayBackStarted':'started','onAVStarted':'av','onPlay':'av','onPlayBackStopped':'terminal','onPlayBackEnded':'terminal'}
    for n in cls.body:
        if not isinstance(n,ast.FunctionDef):continue
        if n.name in events:
            n.body[:0]=ast.parse("from live_reopen import monitor_event\nif monitor_event(self, %r):\n    globals()['_ultima_sessao'] = self.sessao\n    return"%events[n.name]).body
        if n.name=='_ciclo_vast':
            block=next(x for x in ast.walk(n) if isinstance(x,ast.Try) and x.finalbody)
            guard=block.finalbody[0]
            if not isinstance(guard,ast.If) or ast.unparse(guard.test)!='disparou':raise ValueError('Unknown VAST return window')
            guard.test=ast.parse("disparou and not getattr(self, '_live_reopen_window_handled', False)",mode='eval').body
            block.finalbody.insert(1,ast.parse('self._live_reopen_window_handled = False').body[0])
    # Use original text for EVERY untouched function and every original line.
    updated=source
    original_cls=next(n for n in before.body if isinstance(n,ast.ClassDef) and n.name=='MonitorPreRoll')
    orig={n.name:n for n in original_cls.body if isinstance(n,ast.FunctionDef)}
    for n in sorted((n for n in cls.body if isinstance(n,ast.FunctionDef) and (n.name in events or n.name=='_ciclo_vast')),key=lambda n:n.lineno,reverse=True):
        node=orig[n.name];text=''.join(source.splitlines(True)[node.lineno-1:node.end_lineno])
        if n.name in events:
            lines=text.splitlines(True)
            injected="        from live_reopen import monitor_event\n        if monitor_event(self, %r):\n            globals()['_ultima_sessao'] = self.sessao\n            return\n"%events[n.name]
            text=lines[0]+injected+''.join(lines[1:])
        else:
            anchor='                if disparou:\n'
            if text.count(anchor)!=1:raise ValueError('Unknown window indentation')
            text=text.replace(anchor,"                if disparou and not getattr(self, '_live_reopen_window_handled', False):\n",1)
            text=text.replace('                self._em_vast = False', '                self._live_reopen_window_handled = False\n                self._em_vast = False',1)
        updated=replace_function(updated,node,text)
    # Strip ONLY injected dispatches and completed-live window override; all
    # original monitor/frequency/AdMob/VOD logic must reproduce original AST.
    clean=ast.parse(updated);c=next(n for n in clean.body if isinstance(n,ast.ClassDef) and n.name=='MonitorPreRoll')
    for n in c.body:
        if isinstance(n,ast.FunctionDef) and n.name in events:n.body=n.body[2:]
        if isinstance(n,ast.FunctionDef) and n.name=='_ciclo_vast':
            block=next(x for x in ast.walk(n) if isinstance(x,ast.Try) and x.finalbody)
            block.finalbody[0].test=ast.Name(id='disparou',ctx=ast.Load());block.finalbody.pop(1)
    if ast.dump(before)!=ast.dump(clean):raise ValueError('Change outside exact fresh-open operation gate')
    compile(updated,'<live-reopen-monitor-gate>','exec');return updated

def compare(base,output,folder=None):
    if sha(Path(base).read_bytes())!=BASE_SHA:raise ValueError('Wrong working-VAST APK')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output) as b:
        old,new=inventory(a),inventory(b)
        changed=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
        if changed!=sorted([LIVE,MONITOR,NEW]):raise ValueError('Forbidden APK changes '+repr(changed))
        if b.read(LIVE).decode()!=live_transform(a.read(LIVE).decode()):raise ValueError('Unreviewed live changes')
        if b.read(MONITOR).decode()!=monitor_transform(a.read(MONITOR).decode()):raise ValueError('Unreviewed monitor changes')
        if b.read(NEW)!=Path('android-build/live-reopen/live_reopen.py').read_bytes():raise ValueError('Unreviewed fresh-open helper')
        rows=[{'path':k,'before_sha256':old.get(k),'after_sha256':new.get(k),'identical':old.get(k)==new.get(k)} for k in sorted(old.keys()|new.keys())]
    report={'base_sha256':BASE_SHA,'apk_sha256':sha(Path(output).read_bytes()),'changed':changed,'preserved_entries':sum(x['identical'] for x in rows),
            'vast_ad_execution_tracking_events_timers_exactly_unchanged':True,'ads_vast_byte_identical':True,'vod_path_original_ast_identical':True,'other_entries_byte_identical':True}
    if folder:
        folder=Path(folder);(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n');(folder/'preservation.json').write_text(json.dumps(report,indent=2)+'\n')
    return report

def build(base,out,folder):
    base,out,folder=map(Path,(base,out,folder));folder.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Not working-VAST base')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out,'w') as b:
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename)
            if info.filename in (LIVE,MONITOR):
                original=data.decode();updated=(live_transform if info.filename==LIVE else monitor_transform)(original);data=updated.encode()
                (folder/(Path(info.filename).name+'.diff')).write_text(''.join(difflib.unified_diff(original.splitlines(True),updated.splitlines(True),fromfile='working-vast/'+info.filename,tofile='fresh-live-open/'+info.filename)))
            b.writestr(info,data)
        b.writestr(NEW,Path('android-build/live-reopen/live_reopen.py').read_bytes())
    print('::notice title=Fresh live reopen preservation::'+json.dumps(compare(base,out,folder)))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base');p.add_argument('output');p.add_argument('--folder',required=True);a=p.parse_args();build(a.base,a.output,a.folder)
