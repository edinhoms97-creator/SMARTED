#!/usr/bin/env python3
"""Real pinned APK provider -> atomic existing-profile upgrade, controlled VFS."""
import os
from pathlib import Path
import sys
import tempfile
import zipfile
from test_selection_flow import Lab
from patch_selection_flow import PREFIX, ENTRY

lab=Lab()
try:
    with zipfile.ZipFile(os.environ['SELECTION_BASE_APK']) as base, zipfile.ZipFile(os.environ['SELECTION_CANDIDATE_APK']) as candidate:
        directory=Path(lab.tmp.name)/'bootstrap';directory.mkdir()
        for name in ('selection_vast.py','selection-provider.bin','selection-provider.sha256'):
            (directory/name).write_bytes(candidate.read(PREFIX+name))
        gate=lab.gate;gate.__file__=str(directory/'selection_vast.py')
        target=Path(lab.mods['xbmcvfs'].translatePath('special://home/addons/plugin.video.BrazucaPlay.Matrix/default.py'));target.parent.mkdir(parents=True)
        target.write_bytes(base.read(ENTRY));gate.install_provider();assert target.read_bytes()==candidate.read(ENTRY)
        gate.install_provider();assert target.read_bytes()==candidate.read(ENTRY)
        target.write_bytes(b'local modification');gate.install_provider();assert target.read_bytes()==b'local modification'
        (directory/'selection-provider.bin').write_bytes(b'corrupt')
        try:gate.install_provider()
        except ValueError:pass
        else:raise AssertionError('Corrupt payload was accepted')
        print('PASS: exact original upgrade, idempotence, unknown revision untouched, corrupt payload rejected; controlled VFS only.')
finally:lab.close()
