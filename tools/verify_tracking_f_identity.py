#!/usr/bin/env python3
"""Read-only identity recovery. No other APK may become the working base.

GitHub assets are candidates ONLY. Accept bytes iff size AND Dropbox's block
hash match the exact selected file. No app code is executed, changed or built.
"""
import argparse
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

SIZE = 263226677
DROPBOX_HASH = '7b38768e9df8073b8b7f5dca589b32a1fce3e88f797c94b3b1a5b35115b862eb'
BLOCK = 4 * 1024 * 1024
PREFIX = 'assets/addons/service.smarted.bootstrap/'


def hashes(path):
    whole = hashlib.sha256()
    blocks = hashlib.sha256()
    size = 0
    with Path(path).open('rb') as f:
        while True:
            block = f.read(BLOCK)
            if not block:
                break
            size += len(block)
            whole.update(block)
            blocks.update(hashlib.sha256(block).digest())
    return dict(size=size, sha256=whole.hexdigest(), dropbox_content_hash=blocks.hexdigest())


def accepted(record):
    return record['size'] == SIZE and record['dropbox_content_hash'] == DROPBOX_HASH


def api(path):
    return json.loads(subprocess.check_output(['gh', 'api', path]))


def audit(apk, out, origin):
    before = hashes(apk)
    if not accepted(before):
        raise ValueError('Not the user-selected Dropbox file; STOP')
    backup = out / 'backup' / 'SMARTEDTV-TRACKING-F.apk'
    backup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(apk, backup)
    if hashes(backup) != before:
        raise ValueError('Backup verification failed')
    inventory, protected, external = {}, {}, {}
    source_dir = out / 'exact-sources'
    source_dir.mkdir(exist_ok=True)
    mappings = {}
    with zipfile.ZipFile(apk) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError('Duplicate ZIP paths require manual audit')
        for info in z.infolist():
            if info.is_dir():
                continue
            data = z.read(info.filename)
            digest = hashlib.sha256(data).hexdigest()
            inventory[info.filename] = dict(sha256=digest, bytes=len(data))
            name = info.filename
            # Freeze the entire bootstrap, not only known VAST filenames.
            is_protected = name.startswith(PREFIX) or (
                'smarted' in name.lower() and name.endswith('.py') and
                any(s in Path(name).name.lower() for s in ('vast', 'tracking', 'admob', 'ad_return', 'ads_')))
            if is_protected:
                protected[name] = inventory[name]
            is_external = (name.endswith('/default.py') and any(s in name for s in ('BrazucaPlay', 'plugin.video.smarted', 'script.smartedtv.welcome'))) or (name.endswith('.xml') and ('skin.' in name or 'smartedtv.welcome' in name))
            if is_external:
                external[name] = inventory[name]
            if name.endswith('.py') and (is_protected or is_external):
                target = source_dir / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
                text = data.decode('utf-8-sig', errors='replace')
                # Decode known source packing as data, never eval/exec/import.
                import zlib
                for _ in range(50):
                    if not (text.startswith('#encoded by Kodi') or text.startswith("exec((_)(b'")):
                        break
                    tree = ast.parse(text)
                    vals = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, bytes)]
                    if len(vals) != 1:
                        break
                    text = zlib.decompress(base64.b64decode(vals[0][::-1])).decode()
                if text != data.decode('utf-8-sig', errors='replace'):
                    target.with_suffix('.decoded.txt').write_text(text)
            # Exact path correspondence only. A suffix/name match is not proof.
            if name.startswith('assets/addons/'):
                local = 'kodi-addon/' + name[len('assets/addons/'):]
                if Path(local).is_file():
                    local_hash = hashlib.sha256(Path(local).read_bytes()).hexdigest()
                    mappings[local] = dict(apk_path=name, apk_sha256=digest,
                                           repository_sha256=local_hash, identical=local_hash == digest)
        abis = sorted({n.split('/')[1] for n in z.namelist() if n.startswith('lib/') and len(n.split('/')) > 2})
        metadata_names = [n for n in z.namelist() if any(s in Path(n).name.lower() for s in ('provenance', 'build-info', 'build_info', 'preservation', 'commit')) and n.endswith(('.json', '.txt'))]
    report = dict(status='exact-selected-file-recovered', selected_name='SMARTEDTV-TRACKING-F.apk',
                  selected_revision='016619608d1f40d00000003401bbf21', identity=before,
                  origin=origin, backup_verified=True, abis=abis,
                  protected=protected, external_entrypoints=external, repository_comparison=mappings,
                  repository_full_source_correspondence_proven=False, embedded_metadata_candidates=metadata_names,
                  application_files_modified=[], application_code_executed=False, vast_requests_executed=0)
    if hashes(apk) != before:
        raise ValueError('Input changed during read-only audit')
    (out / 'all-entries.json').write_text(json.dumps(inventory, indent=2) + '\n')
    (out / 'identity-audit.json').write_text(json.dumps(report, indent=2) + '\n')
    return report


def emit(name, obj, out):
    out.mkdir(parents=True, exist_ok=True)
    payload = base64.b64encode(gzip.compress(json.dumps(obj).encode())).decode()
    parts = [payload[i:i + 3500] for i in range(0, len(payload), 3500)]
    for i, data in enumerate(parts):
        (out / ('notice-%03d.json' % i)).write_text(json.dumps(dict(part=i, total=len(parts), data=data)))
    print('::notice title=' + name + '::' + json.dumps(dict(parts=len(parts), status=obj['status'])))


def recover(repo, out):
    out.mkdir(parents=True, exist_ok=True)
    releases = []
    page = 1
    while True:
        batch = api(f'repos/{repo}/releases?per_page=100&page={page}')
        releases.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    candidates = [(r, a) for r in releases for a in r.get('assets', [])
                  if a['name'].endswith('.apk') and a['size'] == SIZE]
    results = []
    matches = []
    for release, asset in candidates:
        folder = out / ('candidate-' + str(asset['id']))
        folder.mkdir(exist_ok=True)
        record = dict(tag=release['tag_name'], associated_release_commit=release['target_commitish'],
                      asset_id=asset['id'], asset_name=asset['name'])
        try:
            subprocess.run(['gh', 'release', 'download', release['tag_name'], '--repo', repo,
                            '--pattern', asset['name'], '--dir', str(folder)], check=True)
            apk = folder / asset['name']
            record.update(hashes(apk))
            record['selected_file_match'] = accepted(record)
            record['github_digest_matches'] = asset.get('digest') == 'sha256:' + record['sha256']
            if not record['github_digest_matches']:
                raise ValueError('Asset digest does not match GitHub metadata')
            if record['selected_file_match']:
                if not matches:
                    audit(apk, out, record)
                matches.append(record)
        except (subprocess.CalledProcessError, ValueError) as e:
            record['error'] = type(e).__name__ + ': ' + str(e)
        finally:
            results.append(record)
            # Do not retain mismatching APKs or treat them as an alternative base.
            shutil.rmtree(folder)
    status = 'exact-selected-file-recovered' if matches else 'no-matching-copy-found'
    result = dict(status=status, candidate_count=len(candidates), checked=results, matches=matches)
    (out / 'candidate-comparisons.json').write_text(json.dumps(result, indent=2) + '\n')
    if matches:
        report = json.loads((out / 'identity-audit.json').read_text())
        report['candidate_comparisons'] = result
        (out / 'identity-audit.json').write_text(json.dumps(report, indent=2) + '\n')
        emit('Tracking F identity summary', report, out)
        sources = {}
        for path in (out / 'exact-sources').rglob('*'):
            if path.is_file() and (path.name in ('ao_vivo.py','service.py') or path.name == 'default.py' or path.name == 'default.decoded.txt'):
                sources[str(path.relative_to(out / 'exact-sources'))] = path.read_text(errors='replace')
        sources['status'] = 'verified-exact-file-read-only-sources'
        emit('Tracking F source summary', sources, out / 'source-notices')
    else:
        emit('Tracking F identity summary', result, out)
    return bool(matches)


def read_existing(repo, run, out):
    if not run.isdecimal():raise ValueError('Numeric audit run required')
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(['gh','run','download',run,'--repo',repo,'--name','tracking-f-exact-base-audit','--dir',str(out/'artifact')],check=True)
    audit_path=next((out/'artifact').rglob('identity-audit.json'))
    report=json.loads(audit_path.read_text())
    if not accepted(report['identity']):raise ValueError('Unverified artifact')
    root=audit_path.parent/'exact-sources'
    sources={'status':'verified-exact-navigation-sources'}
    for path in root.rglob('*'):
        if not path.is_file():continue
        name=str(path.relative_to(root))
        if 'plugin.video.BrazucaPlay.Matrix/' in name and path.name=='default.decoded.txt':
            sources[name]=path.read_text()
        if 'plugin.video.smarted/' in name and path.name=='default.py':
            sources[name]=path.read_text()
    sources['available_source_index']=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()]
    emit('Tracking F identity summary',report,out)
    emit('Tracking F source summary',sources,out/'source-notices')
    return True


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--repo', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--read-run')
    args = p.parse_args()
    raise SystemExit(0 if (read_existing(args.repo,args.read_run,args.out) if args.read_run else recover(args.repo,args.out)) else 2)
