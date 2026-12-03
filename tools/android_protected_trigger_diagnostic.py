#!/usr/bin/env python3
"""Read-only diagnostic of exact candidate using existing Kodi UI/catalog RPC.

No injected addon, module patch, flag write, tag substitution, TLS interception,
service replacement, synthetic callback or direct call to the ad engine.
Unobserved HTTP bodies/flags are UNKNOWN, never inferred as no-fill or success.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import time
import unicodedata
import zipfile
from kodi_lab_rpc import request

APK_SHA = '1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
RULES = '/storage/emulated/0/Android/data/smartedtv.full/files/.kodi/userdata/addon_data/service.smarted.bootstrap/ads-regra.json'
KODI_LOG = '/storage/emulated/0/Android/data/smartedtv.full/files/.kodi/temp/kodi.log'
UNKNOWN = 'unknown-not-observed'


def plan():
    sequence = [('vod', 'movie-%d' % n) for n in range(1, 6)]
    sequence += [('live', 'channel-%d' % n) for n in range(1, 6)]
    sequence += [('vod', 'movie-1'), ('live', 'channel-1'), ('vod', 'movie-2')]
    sequence += [('live', 'channel-1'), ('live', 'channel-2'), ('live', 'channel-1')]
    return [dict(phase=p, number=i, kind=k, selection=s, status='not-run',
                 reason='prerequisites-not-established', vast_request=UNKNOWN,
                 vast_response=UNKNOWN, no_fill=UNKNOWN, http_error=UNKNOWN,
                 xml_error=UNKNOWN, creative_loaded=UNKNOWN, ad_started=UNKNOWN,
                 impression=UNKNOWN, complete=UNKNOWN, content_opened=UNKNOWN)
            for p in (1, 2) for i, (k, s) in enumerate(sequence, 1)]


def stability_plan():
    sequence = [
        ('vod', 'movie-1', 'select'), ('vod', 'movie-2', 'select'),
        ('vod', 'movie-3', 'select'), ('live', 'channel-1', 'select'),
        ('live', 'channel-1', 'observe-return-no-selection'),
        ('live', 'channel-2', 'select'), ('live', 'channel-3', 'select'),
        ('vod', 'movie-4', 'observe-live-vod-transition'),
        ('vod', 'movie-4', 'select'), ('vod', 'movie-4', 'restart'),
    ]
    return [dict(phase=p, number=i, kind=k, selection=name, operation=op,
                 status='not-run', reason='prerequisites-not-established',
                 vast_request=UNKNOWN, http_response=UNKNOWN, xml_result=UNKNOWN,
                 no_fill=UNKNOWN, http_error=UNKNOWN, xml_error=UNKNOWN,
                 media_available=UNKNOWN, ad_started=UNKNOWN, impression=UNKNOWN,
                 quartiles=UNKNOWN, complete=UNKNOWN, player_released=UNKNOWN,
                 content_opened=UNKNOWN)
            for p in (1, 2) for i, (k, name, op) in enumerate(sequence, 1)]


def normalize(s):
    return ''.join(c for c in unicodedata.normalize('NFD', re.sub(r'\[[^]]*\]', '', s).lower())
                   if unicodedata.category(c) != 'Mn')


def wait_original_home(attempts=30):
    """Observe existing GUI readiness; never activate Home or write settings."""
    observations = []
    for _ in range(attempts):
        gui = request('GUI.GetProperties', {'properties': ['currentwindow', 'currentcontrol']}, timeout=5)
        observations.append(gui)
        window = gui.get('result', {}).get('currentwindow', {})
        if window.get('id') == 10000:
            return True, observations
        time.sleep(2)
    return False, observations


def run_diagnostic(adb, evidence, apk):
    out = Path(evidence) / 'protected-trigger'
    out.mkdir(parents=True, exist_ok=True)
    stability = os.environ.get('SMARTED_VAST_STABILITY_DIAGNOSTIC') == 'true'
    report = dict(apk_sha256=hashlib.sha256(Path(apk).read_bytes()).hexdigest(),
                  apk_modified=False, engine_modified=False, runtime_injection=False,
                  method='existing native Kodi catalog RPC; original service remains running',
                  fixture_vast_used=False, production_provider='original tag only, if original engine calls it',
                  cases=stability_plan() if stability else plan(), retry_after_failure=dict(status='not-run', reason='no-observed-failure-yet'),
                  private_flags=UNKNOWN, vast_http_body=UNKNOWN, blocker=None)
    def save():
        (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    def cmd(*args, timeout=30):
        try:
            r = subprocess.run([adb, '-s', 'emulator-5554', *args], capture_output=True, timeout=timeout)
            return r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            return None, b'timeout'
    def capture(name):
        folder = out / name
        folder.mkdir(exist_ok=True)
        for filename, args in [('kodi.log', ('exec-out', 'cat', KODI_LOG)),
                               ('logcat.txt', ('logcat', '-d', '-v', 'threadtime')),
                               ('ads-regra-read.json', ('exec-out', 'cat', RULES)),
                               ('screen.png', ('exec-out', 'screencap', '-p'))]:
            code, raw = cmd(*args)
            (folder / filename).write_bytes(raw)
            report.setdefault('capture_commands', []).append(dict(snapshot=name, file=filename, code=code))
        states = {m: request(m, params, timeout=5) for m, params in (
            ('GUI.GetProperties', {'properties': ['currentwindow', 'currentcontrol']}),
            ('Player.GetActivePlayers', None),
            ('XBMC.GetInfoLabels', {'labels': ['Player.FilenameAndPath', 'VideoPlayer.Title',
                                              'VideoPlayer.ChannelName', 'System.CurrentWindow']})
        )}
        (folder / 'rpc.json').write_text(json.dumps(states, ensure_ascii=False, indent=2))
        return states
    try:
        if report['apk_sha256'] != APK_SHA:
            raise RuntimeError('wrong-candidate-sha256')
        # Runtime files are only READ; do not install an extra lab service.
        report['adb_root_read_access'] = cmd('root')[0]
        cmd('wait-for-device')
        report['rpc_forward'] = cmd('forward', 'tcp:19090', 'tcp:9090')[0]
        report['rpc_ping'] = request('JSONRPC.Ping', timeout=5)
        capture('initial')
        if report['rpc_ping'].get('result') != 'pong':
            raise RuntimeError('existing-kodi-rpc-unavailable-no-settings-override')
        # Select original free-with-ads button only if an exact label from the
        # candidate's welcome XML is visibly focused. Never change VIP/license.
        with zipfile.ZipFile(apk) as z:
            import xml.etree.ElementTree as ET
            layout_path = next(n for n in z.namelist() if n.startswith('assets/addons/script.smartedtv.welcome/') and n.endswith('/1080i/DialogWelcome.xml'))
            layout = ET.fromstring(z.read(layout_path))
            target = next(n.findtext('label') for n in layout.iter('control') if n.get('id') == '312')
        report['free_choice_label'] = target
        navigation = []
        for i in range(16):
            gui = request('GUI.GetProperties', {'properties': ['currentwindow', 'currentcontrol']}, timeout=5).get('result', {})
            label = gui.get('currentcontrol', {}).get('label', '')
            navigation.append(gui)
            if target and normalize(label) == normalize(target):
                report['free_choice_selection'] = request('Input.Select')
                time.sleep(10)
                break
            # Only navigate on welcome/dialog screens; don't activate an item
            # accidentally from Home or a catalogue.
            window = normalize(gui.get('currentwindow', {}).get('label', ''))
            if 'home' in window or not label:
                break
            request('Input.Right' if i % 3 != 2 else 'Input.Down')
            time.sleep(.3)
        report['welcome_navigation'] = navigation
        # A modal can be visible while JSON-RPC reports the window behind it.
        # Use ONLY the candidate's exact original control geometry and require
        # the existing onClick log as acknowledgement, never a guessed tap.
        import io
        from PIL import Image
        def clicked(control, seconds=12):
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                _, raw = cmd('exec-out', 'cat', KODI_LOG)
                if ('control_id=' + str(control)) in raw.decode(errors='replace'):
                    return True
                time.sleep(.5)
            return False
        def tap_original(control):
            node = next(n for n in layout.iter('control') if n.get('id') == str(control))
            values = {c.tag: c.text for c in node}
            _, raw = cmd('exec-out', 'screencap', '-p')
            image = Image.open(io.BytesIO(raw))
            w, h = image.size
            x = (float(values['left']) + float(values['width']) / 2) * w / 1920
            y = (float(values['top']) + float(values['height']) / 2) * h / 1080
            return cmd('shell', 'input', 'tap', str(round(x)), str(round(y)))[0]
        if not report.get('free_choice_selection'):
            _, raw = cmd('exec-out', 'screencap', '-p')
            image = Image.open(io.BytesIO(raw)).convert('L')
            w, h = image.size
            fractions = []
            for l, t, r, b in ((.43, .32, .56, .58), (.75, .31, .90, .57)):
                crop = image.crop((int(l*w), int(t*h), int(r*w), int(b*h)))
                fractions.append(sum(crop.histogram()[180:]) / (crop.width * crop.height))
            report['welcome_qr_bright_fractions'] = fractions
            if all(v > .12 for v in fractions):
                report['free_choice_exact_geometry_tap'] = tap_original(312)
            elif stability and navigation[-1].get('currentwindow', {}).get('id') == 10000:
                # Original welcome watchdog can already have opened Home.
                # No welcome cards + observed Home: do not tap or send Back.
                report['home_already_observed_without_welcome_cards'] = True
            else:
                raise RuntimeError('original-free-choice-not-visible-no-speculative-tap')
        already_home = report.get('home_already_observed_without_welcome_cards', False)
        report['free_choice_callback_confirmed'] = False if already_home else clicked(312)
        if not report['free_choice_callback_confirmed']:
            if not stability:
                raise RuntimeError('original-free-choice-callback-not-confirmed')
            if already_home:
                report['entry_method'] = 'original watchdog already opened observed Home; NO free-button click, tap or Back issued'
            else:
                # Different laboratory entry path: ONE original Kodi Back.
                # Never write VIP, ads settings or invoke the handler directly.
                report['original_back_action'] = request('Input.Back', timeout=5)
                ready, observations = wait_original_home()
                report['after_original_back_gui'] = observations[-1]
                report['home_readiness_observations'] = observations
                report['home_after_back_confirmed'] = ready
                if not ready:
                    raise RuntimeError('original-back-home-not-ready-after-observation-budget')
                report['entry_method'] = 'original Back then observed Home id 10000; NOT a confirmed free-button click'
            report['selection_eligibility'] = UNKNOWN
        else:
            time.sleep(3)
            report['continue_exact_geometry_tap'] = tap_original(906)
            report['continue_callback_confirmed'] = clicked(906)
            if not report['continue_callback_confirmed']:
                raise RuntimeError('original-continue-with-ads-callback-not-confirmed')
        time.sleep(10)
        capture('after-free-choice-navigation')
        # Discover real catalog entries; no fabricated route, sample or direct
        # endpoint probe is counted as a movie/channel selection.
        root = 'plugin://plugin.video.BrazucaPlay.Matrix/'
        report['original_catalog_addon'] = request('Addons.GetAddonDetails', {
            'addonid': 'plugin.video.BrazucaPlay.Matrix',
            'properties': ['version', 'enabled', 'path']}, timeout=10)
        report['catalog_rpc_wait_seconds'] = 120 if stability else 25
        directories = []
        def listing(route):
            r = request('Files.GetDirectory', {'directory': route, 'media': 'video',
                        'properties': ['title']}, timeout=report['catalog_rpc_wait_seconds'])
            directories.append(dict(route=route, response=r))
            (out / 'catalog.json').write_text(json.dumps(directories, ensure_ascii=False, indent=2))
            if r.get('transport_error'):
                raise RuntimeError('original-catalog-rpc-transport-error; not a VAST timeout or no-fill')
            if r.get('error'):
                raise RuntimeError('original-catalog-rpc-error; not a VAST response')
            return r.get('result', {}).get('files', [])
        top = listing(root)
        pools = {}
        for kind, words in [('vod', ('filme',)), ('live', ('ao vivo', 'canais', 'tv online'))]:
            queue = [(f['file'], 0) for f in top if f.get('filetype') == 'directory'
                     and any(w in normalize(f.get('label', '')) for w in words)]
            pool = []
            seen = set()
            while queue and len(pool) < 5 and len(seen) < 10:
                route, depth = queue.pop(0)
                if route in seen:
                    continue
                seen.add(route)
                for item in listing(route):
                    label = normalize(item.get('label', ''))
                    if any(w in label for w in ('busca', 'pesquis', 'proxim', 'configur', 'adult', '+18', 'favorit')):
                        continue
                    if item.get('filetype') == 'file' and item.get('file'):
                        if item['file'] not in {f['file'] for f in pool}:
                            pool.append(item)
                    elif depth < 3 and item.get('filetype') == 'directory' and item.get('file'):
                        queue.append((item['file'], depth + 1))
            pools[kind] = pool[:5]
        report['catalog_pool'] = pools
        if not any(pools.values()):
            raise RuntimeError('five-distinct-playable-catalog-items-per-kind-not-discovered')
        # Original Player.Open receives original catalog/plugin routes. No call
        # to mostrar_preroll/testar_anuncio, no force, no fabricated callbacks.
        for row in report['cases']:
            operation = row.get('operation', 'select')
            if operation == 'restart':
                row['stop_code'] = cmd('shell', 'am', 'force-stop', 'smartedtv.full')[0]
                row['launch_code'] = cmd('shell', 'am', 'start', '-W', '-n', 'smartedtv.full/.Splash')[0]
                row['status'] = 'restart-attempted-not-playback-proof'
                row['reason'] = 'profile-not-cleared; verify logs'
                time.sleep(100)
                cmd('forward', 'tcp:19090', 'tcp:9090')
                ready, observations = wait_original_home(attempts=5)
                if not ready:
                    row['original_back_after_restart'] = request('Input.Back', timeout=5)
                    ready, more = wait_original_home()
                    observations.extend(more)
                row['home_readiness_observations'] = observations
                row['home_confirmed'] = ready
                capture('p%d-restarted' % row['phase'])
                save()
                if not ready:
                    raise RuntimeError('original-home-not-ready-after-actual-restart')
                continue
            if operation.startswith('observe-'):
                row['native_observation'] = capture('p%d-%02d-observe' % (row['phase'], row['number']))
                row['status'] = 'observation-only-no-selection-issued'
                row['reason'] = 'not a playback or tracking approval; correlate with original preceding/next content logs'
                save()
                continue
            if not stability and row['phase'] == 2 and row['number'] == 1:
                report['restart_stop'] = cmd('shell', 'am', 'force-stop', 'smartedtv.full')[0]
                report['restart_launch'] = cmd('shell', 'am', 'start', '-W', '-n', 'smartedtv.full/.Splash')[0]
                time.sleep(100)
                cmd('forward', 'tcp:19090', 'tcp:9090')
            index = int(row['selection'].split('-')[1]) - 1
            if index >= len(pools[row['kind']]):
                row['reason'] = 'distinct-catalog-item-not-discovered'
                save()
                continue
            item = pools[row['kind']][index]
            row['catalog_item'] = item
            before = capture('p%d-%02d-before' % (row['phase'], row['number']))
            row['selection_response'] = request('Player.Open', {'item': {'file': item['file']}}, timeout=10)
            row['status'] = 'selection-attempted-outcome-needs-log-analysis'
            row['reason'] = 'rpc-ack-is-not-playback-proof'
            time.sleep(90)  # original 45s ad limit + original return/resolve budget
            after = capture('p%d-%02d-after' % (row['phase'], row['number']))
            row['native_before'] = before
            row['native_after'] = after
            save()
        report['blocker'] = 'HTTP-bodies-and-private-flags-not-exposed-by-existing-read-only-interfaces'
    except Exception as e:
        report['blocker'] = str(e)
        for row in report['cases']:
            if row['status'] == 'not-run':
                row['reason'] = str(e)
    finally:
        try:
            capture('final')
        except Exception as e:
            report['final_capture_error'] = type(e).__name__
        save()
        # Compact annotations do NOT publish catalog credentials or full URLs.
        safe = {k: report[k] for k in ('apk_sha256', 'apk_modified', 'engine_modified',
                                      'runtime_injection', 'fixture_vast_used', 'blocker')}
        safe['case_counts'] = {status: sum(row['status'] == status for row in report['cases'])
                               for status in {row['status'] for row in report['cases']}}
        print('::notice title=Protected trigger diagnostic status::' + json.dumps(safe))
        for offset in range(0, len(report['cases']), 8):
            cases = [{k: row[k] for k in ('phase', 'number', 'kind', 'status', 'reason')}
                     for row in report['cases'][offset:offset + 8]]
            print('::notice title=Protected trigger case status::' + json.dumps({'part': offset // 8, 'cases': cases}))
    return report
