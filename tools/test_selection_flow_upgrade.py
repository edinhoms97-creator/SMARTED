#!/usr/bin/env python3
"""Pinned original variants -> matching atomic profile upgrade, controlled VFS."""
import io
import os
from pathlib import Path
import zipfile
from test_selection_flow import Lab
from patch_selection_flow import PREFIX, ENTRY, PACKAGE, MEMBER, PROVIDER_SHA
lab=Lab()
try:
    with zipfile.ZipFile(os.environ['SELECTION_BASE_APK']) as base, zipfile.ZipFile(os.environ['SELECTION_CANDIDATE_APK']) as candidate:
        directory=Path(lab.tmp.name)/'bootstrap';directory.mkdir()
        for name in ('selection_vast.py','selection-providers.zip','selection-providers.json'):
            (directory/name).write_bytes(candidate.read(PREFIX+name))
        gate=lab.gate;gate.__file__=str(directory/'selection_vast.py')
        target=Path(lab.mods['xbmcvfs'].translatePath('special://home/addons/plugin.video.BrazucaPlay.Matrix/default.py'));target.parent.mkdir(parents=True)
        target.write_bytes(base.read(ENTRY));gate.install_provider();assert target.read_bytes()==candidate.read(ENTRY)
        gate.install_provider();assert target.read_bytes()==candidate.read(ENTRY)
        with zipfile.ZipFile(io.BytesIO(base.read(PACKAGE))) as a, zipfile.ZipFile(io.BytesIO(candidate.read(PACKAGE))) as b:
            target.write_bytes(a.read(MEMBER));gate.install_provider();assert target.read_bytes()==b.read(MEMBER)
            assert all(a.read(p)==b.read(p) for p in a.namelist() if p!=MEMBER)
        target.write_bytes(b'local modification');gate.install_provider();assert target.read_bytes()==b'local modification'
        target.write_bytes(base.read(ENTRY))
        with zipfile.ZipFile(directory/'selection-providers.zip','w') as corrupt:corrupt.writestr(PROVIDER_SHA+'.py',b'corrupt')
        try:gate.install_provider()
        except ValueError:pass
        else:raise AssertionError('Corrupt payload was accepted')
        print('PASS: both exact original upgrades, idempotence, unchanged nested members, unknown revision untouched, corrupt payload rejected; controlled VFS only.')
finally:lab.close()
