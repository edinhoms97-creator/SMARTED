#!/usr/bin/env python3
"""Exact original monitor/rules with real Python worker threads and engine doubles.

NOT Android/Kodi playback. No network, SDK, VAST XML, media or pixels. Named
outcomes model engine return/raise only, never actual completion/timeout proof.
No proposed correction is loaded or applied by this probe.
"""
import ast
import hashlib
import json
from pathlib import Path
import threading
import time
import types
from probe_vast_session_failures import SMART_SHA, RULE_SHA


def rules_environment(text):
    if hashlib.sha256(text.encode()).hexdigest() != RULE_SHA:
        raise ValueError('Wrong recovered rules')
    tree = ast.parse(text)
    env = {'time': time}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            try:
                value = ast.literal_eval(node.value)
            except (ValueError, TypeError):
                continue
            for target in node.targets:
                if isinstance(target, ast.Name):
                    env[target.id] = value
    exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef)],
                            type_ignores=[]), '<original-rules-memory-only>', 'exec'), env)
    env['_caminho'] = lambda: None
    return env


class Harness:
    def __init__(self, source, rules, fault=None):
        if hashlib.sha256(source.encode()).hexdigest() != SMART_SHA:
            raise ValueError('Wrong recovered monitor')
        self.fault = fault
        self.mode = 'success-result-double'
        self.path = ''
        self.opens = 0
        self.starts = 0
        self.errors = []
        self.logs = []
        self.worker = None
        self.entered = threading.Event()
        self.release = threading.Event()
        self.rules = rules_environment(rules)
        outer = self

        class Worker:
            def __init__(self, target, args, **kwargs):
                self.thread = threading.Thread(target=self.execute, args=(target, args), **kwargs)
                outer.worker = self.thread

            def execute(self, target, args):
                try:
                    target(*args)
                except Exception as exc:
                    outer.errors.append(type(exc).__name__)

            def start(self):
                outer.starts += 1
                if outer.fault == 'thread-start-failure':
                    outer.worker = None
                    raise RuntimeError('controlled start failure before worker execution')
                self.thread.start()
                if not outer.entered.wait(3):
                    raise RuntimeError('harness worker did not enter engine double')

        def engine(*args):
            self.opens += 1
            self.entered.set()
            if not self.release.wait(3):
                raise RuntimeError('harness release deadline, not a VAST timeout')
            if self.mode == 'engine-exception-double':
                raise OSError('controlled engine exception')
            return self.mode == 'success-result-double'

        def normalize(path):
            if self.fault == 'return-key-failure':
                raise ValueError('controlled normalization error, not observed in Kodi')
            return path

        self.env = {'_BasePlayer': object, 'time': time,
                    'threading': types.SimpleNamespace(Lock=threading.Lock, Thread=Worker),
                    'usar_vast': lambda: True, 'android': lambda: True,
                    'abrir_anuncio': engine, '_normalizar_caminho_chave': normalize,
                    '_chave_conteudo': lambda path: path, '_e_video': lambda p: True,
                    'xbmc': types.SimpleNamespace(getInfoLabel=lambda key: '', LOGWARNING=2),
                    'ads_regra': types.SimpleNamespace(**self.rules),
                    'vip_ativo': lambda: False, 'intervalo_configurado': lambda: 0,
                    'ATIVIDADE_PREROLL': 'original-activity-not-launched',
                    '_LOCK_OPORTUNIDADE': threading.Lock(), 'esquecer': lambda: None}
        nodes = [n for n in ast.parse(source).body if
                 (isinstance(n, ast.ClassDef) and n.name == 'MonitorPreRoll') or
                 (isinstance(n, ast.FunctionDef) and n.name == 'mostrar_preroll')]
        exec(compile(ast.Module(body=nodes, type_ignores=[]), '<original-callbacks-not-patched>', 'exec'), self.env)
        self.restart_monitor()

    def restart_monitor(self):
        self.monitor = self.env['MonitorPreRoll'](lambda *args: self.logs.append(str(args[0])), 0)
        self.monitor.retomada = False
        self.monitor._caminho = lambda: self.path
        self.monitor._vigiar_imagem = lambda path: None
        self.monitor._garantir_player_tela_cheia = lambda: None

    def select(self, path, mode='success-result-double', observe_only=False):
        self.path, self.mode = path, mode
        self.entered.clear()
        self.release.clear()
        before, starts, errors = self.opens, self.starts, len(self.errors)
        self.monitor.onPlayBackStarted()
        self.monitor.onAVStarted()
        # Kodi can notify again while the worker is active. Not a new selection.
        self.monitor.onAVStarted()
        self.release.set()
        if self.worker and self.worker.is_alive():
            self.worker.join(3)
            if self.worker.is_alive():
                raise RuntimeError('harness worker did not terminate')
        return {'content': path, 'operation': 'automatic-return-callback-double' if observe_only else 'selection-callback-double',
                'engine_outcome_double': mode, 'engine_calls_delta': self.opens-before,
                'worker_starts_delta': self.starts-starts, 'em_vast_after_worker': self.monitor._em_vast,
                'vast_lock_held': self.monitor._vast_lock.locked(),
                'worker_exceptions': self.errors[errors:], 'rules_after': self.rules['_ler'](),
                'vast_request': 'not-executed-controlled-harness', 'actual_complete': 'not-observed',
                'tracking_pixels_sent': 0, 'native_playback': False}


def analyze(reference, out):
    root, out = Path(reference), Path(out)
    source = (root/'smart_ads.py').read_text()
    rules = (root/'ads_regra.py').read_text()
    faults = []
    for fault in ('thread-start-failure', 'return-key-failure'):
        h = Harness(source, rules, fault)
        rows = [h.select('movie-A'), h.select('movie-B'), h.select('channel-A'), h.select('channel-B')]
        assert all(r['em_vast_after_worker'] and not r['vast_lock_held'] for r in rows)
        assert all(r['engine_calls_delta'] == 0 for r in rows[1:])
        assert rows[0]['engine_calls_delta'] == (0 if fault == 'thread-start-failure' else 1)
        faults.append({'fault': fault, 'rows': rows, 'callback_logs': h.logs,
                       'worker_exceptions': h.errors, 'stuck_flag_proven_under_injected_fault': True})
    h = Harness(source, rules)
    cycles = []
    sequence = [('movie-A', 'success-result-double'), ('movie-B', 'timeout-false-result-double'),
                ('movie-C', 'failure-false-result-double'), ('channel-A', 'success-result-double'),
                ('channel-A', 'success-result-double'), ('channel-B', 'engine-exception-double'),
                ('channel-C', 'success-result-double'), ('movie-D', 'success-result-double')]
    for phase in (1, 2):
        if phase == 2:
            h.restart_monitor()  # Harness object only, NOT an Android restart.
        for number, (path, mode) in enumerate(sequence, 1):
            row = h.select(path, mode, observe_only=number == 5)
            row.update(phase=phase, number=number)
            assert row['engine_calls_delta'] == (0 if number == 5 else 1)
            assert not row['em_vast_after_worker'] and not row['vast_lock_held']
            cycles.append(row)
    report = {'method': 'hash-verified ORIGINAL AST, actual Python worker threads, engine/Kodi doubles, no proposed patch applied',
              'native_android': False, 'real_inventory': False, 'network_requests': 0,
              'production_pixels_sent': 0, 'application_files_modified': [],
              'smart_ads_sha256': SMART_SHA, 'ads_regra_sha256': RULE_SHA,
              'fault_reproductions': faults, 'consecutive_controlled_callbacks': cycles,
              'limits': 'Engine booleans/exceptions model success/timeout/failure only. No request, HTTP, XML, media, native release, completion or tracking validated. Monitor reinstantiation is NOT Android restart.'}
    out.mkdir(parents=True, exist_ok=True)
    (out/'original-callback-cycles.json').write_text(json.dumps(report, indent=2)+'\n')
    return report


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('reference'); p.add_argument('out')
    args = p.parse_args()
    print(json.dumps(analyze(args.reference, args.out), indent=2))
