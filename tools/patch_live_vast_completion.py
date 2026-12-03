#!/usr/bin/env python3
"""One live-watchdog function only, on exact APK with user-confirmed perfect VOD."""
import argparse,ast,difflib,hashlib,json,zipfile
from pathlib import Path
from apk_preservation import inventory,SIGNATURE

BASE_SHA='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
ENTRY='assets/addons/service.smarted.bootstrap/ao_vivo.py'
SOURCE_SHA='a4bed2804d3d3b9e74462e5cb19aa23b6451b02200e87ab4aa5a09ac607d2a9c'
GUARD="        if getattr(player, '_em_vast', False):\n            return 'ignorado'\n"


def sha(data):return hashlib.sha256(data).hexdigest()


def transform(source):
    tree=ast.parse(source)
    node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='vigiar')
    original=ast.get_source_segment(source,node)
    updated=original
    anchor='    limite = time.time() + max(2.0, espera)'
    if updated.count(anchor)!=1:raise ValueError('Unknown live watcher deadline')
    updated=updated.replace(anchor,"    if getattr(player, '_em_vast', False):\n        return 'ignorado'\n"+anchor,1)
    anchor='    while time.time() < limite:\n'
    if updated.count(anchor)!=1:raise ValueError('Unknown live watcher loop')
    updated=updated.replace(anchor,anchor+GUARD,1)
    # Serialize ONLY the existing live fallback with the already-existing VAST
    # cycle lock. A stale watcher never waits behind an ad or reopens its channel.
    anchor="    if log:\n        log('[AoVivo] canal sem imagem depois de"
    index=updated.find(anchor)
    if index<0 or updated.count(anchor)!=1:raise ValueError('Unknown live fallback')
    tail=updated[index:]
    lock_block="""    vast_lock = getattr(player, '_vast_lock', None)
    vast_locked = False
    if vast_lock is not None:
        vast_locked = vast_lock.acquire(False)
        if not vast_locked:
            return 'ignorado'
    try:
        if getattr(player, '_em_vast', False):
            return 'ignorado'
"""
    lock_block+='\n'.join('    '+line if line else '' for line in tail.split('\n'))
    lock_block+="\n    finally:\n        if vast_locked:\n            vast_lock.release()"
    updated=updated[:index]+lock_block
    # Text span replacement preserves every other function/import/constant byte.
    lines=source.splitlines(keepends=True)
    start=sum(len(x) for x in lines[:node.lineno-1])+node.col_offset
    if source[start:start+len(original)]!=original:raise ValueError('Wrong function coordinates')
    after=source[:start]+updated+source[start+len(original):]
    old_other=[ast.dump(n) for n in tree.body if not(isinstance(n,ast.FunctionDef) and n.name=='vigiar')]
    new_other=[ast.dump(n) for n in ast.parse(after).body if not(isinstance(n,ast.FunctionDef) and n.name=='vigiar')]
    if old_other!=new_other:raise ValueError('Change outside live watchdog')
    # Remove guards and unwrap lock to prove original recovery body unchanged.
    restored=updated.replace("    if getattr(player, '_em_vast', False):\n        return 'ignorado'\n",'',1)
    restored=restored.replace(GUARD,'',1)
    restored=restored[:restored.index('    vast_lock = getattr(')]+tail
    if restored!=original:raise ValueError('Changed original timer/recovery logic')
    compile(after,'<live-VAST-watchdog-only>','exec')
    return after


def compare(base,output,folder=None):
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(output) as b:
        before,after=inventory(a),inventory(b)
        changed=sorted(k for k in before.keys()|after.keys() if before.get(k)!=after.get(k))
        if changed!=[ENTRY]:raise ValueError('Forbidden APK changes: '+repr(changed))
        if b.read(ENTRY).decode()!=transform(a.read(ENTRY).decode()):raise ValueError('Unreviewed live watchdog code')
        rows=[dict(path=k,before_sha256=before.get(k),after_sha256=after.get(k),identical=before.get(k)==after.get(k)) for k in sorted(before.keys()|after.keys())]
    if folder:(folder/'all-entries.json').write_text(json.dumps(rows,indent=2)+'\n')
    return dict(base_build=46466727859,base_sha256=BASE_SHA,changed=changed,changed_functions=['ao_vivo.vigiar'],preserved_entries=sum(r['identical'] for r in rows),
                ads_vast_tracking_frequency_and_monitor_byte_identical=True,vod_playback_resume_byte_identical=True,
                live_original_timeout_and_fallback_logic_preserved=True,all_other_resources_byte_identical=True)


def build(base,out,folder):
    if sha(base.read_bytes())!=BASE_SHA:raise ValueError('Not the user-confirmed working VOD APK')
    folder.mkdir(parents=True,exist_ok=True);out.parent.mkdir(parents=True,exist_ok=True)
    backup=folder/'reference-original.apk'
    if not backup.exists():backup.write_bytes(base.read_bytes());backup.chmod(0o444)
    if sha(backup.read_bytes())!=BASE_SHA:raise ValueError('Original backup mismatch')
    with zipfile.ZipFile(base) as a,zipfile.ZipFile(out,'w') as b:
        if sha(a.read(ENTRY))!=SOURCE_SHA:raise ValueError('Unknown original live watcher source')
        b.comment=a.comment
        for info in a.infolist():
            if SIGNATURE.fullmatch(info.filename):continue
            data=a.read(info.filename)
            if info.filename==ENTRY:
                old=data.decode();new=transform(old);data=new.encode()
                (folder/'ao_vivo.py.diff').write_text(''.join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile='46466727859/ao_vivo.py',tofile='live-VAST-completion/ao_vivo.py')))
            b.writestr(info,data)
    r=compare(base,out,folder);r['original_backup_sha256']=sha(backup.read_bytes())
    (folder/'source-preservation.json').write_text(json.dumps(r,indent=2)+'\n')
    print('::notice title=Live VAST completion source audit::'+json.dumps(r))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('base',type=Path);p.add_argument('output',type=Path);p.add_argument('--folder',type=Path,required=True);args=p.parse_args();build(args.base,args.output,args.folder)
