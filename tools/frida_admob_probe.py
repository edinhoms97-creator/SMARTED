#!/usr/bin/env python3
"""Attach before app resume and log selected ad entrypoints. Diagnostic only."""
import argparse
import json
from pathlib import Path
import subprocess
import time
import threading
import frida


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--startup-wait', type=int, default=35, choices=range(1, 181))
    parser.add_argument('--script', type=Path, default=Path('tools/frida_admob_probe.js'))
    args = parser.parse_args()
    events = []
    start = time.monotonic()
    lock = threading.Lock()

    def record(event):
        with lock:
            event['seconds'] = round(time.monotonic() - start, 3)
            events.append(event)
            args.output.write_text(json.dumps(events, indent=2) + '\n')

    def message(item, data):
        if item.get('type') == 'send' and isinstance(item.get('payload'), dict):
            payload = {key: value for key, value in item['payload'].items() if key in ('event', 'method', 'overloads', 'error')}
            record(payload)
        elif item.get('type') == 'error':
            # Do not persist stack traces, which can contain private runtime values.
            record({'event': 'script_error'})

    def app_state(stage):
        # Keep only app-owned activity identifiers, not a raw device dump.
        import re
        info = subprocess.run(['adb', 'shell', 'dumpsys', 'activity', 'activities'],
                              capture_output=True, text=True, timeout=20, check=False).stdout
        active = [line for line in info.splitlines()
                  if 'mResumedActivity:' in line or 'topResumedActivity=' in line]
        activity = None
        for line in active:
            match = re.search(r'smartedtv\.full/([A-Za-z0-9_.$]+)', line)
            if match:
                activity = match.group(1)
                break
        pids = subprocess.run(['adb', 'shell', 'pidof', 'smartedtv.full'],
                              capture_output=True, text=True, timeout=10, check=False).stdout.strip()
        record({'event': stage, 'process_alive': bool(pids), 'app_top_activity': activity})

    device = frida.get_usb_device(timeout=20)
    pid = device.spawn(['smartedtv.full'])
    record({'event': 'spawned'})
    try:
        session = device.attach(pid)
        script = session.create_script(args.script.read_text())
        script.on('message', message)
        script.load()
        record({'event': 'script_loaded'})
        device.resume(pid)
        record({'event': 'resumed'})
        time.sleep(args.startup_wait)
        app_state('after_start')
        subprocess.run(['adb', 'shell', 'input', 'keyevent', 'KEYCODE_HOME'], timeout=15, check=True, stdout=subprocess.DEVNULL)
        record({'event': 'background_requested'})
        time.sleep(5)
        subprocess.run(['adb', 'shell', 'monkey', '-p', 'smartedtv.full', '-c',
                        'android.intent.category.LAUNCHER', '1'], timeout=30, check=True, stdout=subprocess.DEVNULL)
        record({'event': 'foreground_requested'})
        time.sleep(20)
        app_state('after_foreground')
        record({'event': 'capture_finished'})
    finally:
        try:
            device.resume(pid)
        except Exception:
            pass
        try:
            session.detach()
        except Exception:
            pass


if __name__ == '__main__':
    main()
