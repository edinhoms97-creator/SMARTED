"""VAST attempt ownership/cleanup only. No ad selector, tracking sender or SDK.
Native observers still belong to their creating worker. Never abandon a live
worker and release its lock on a timer: that would allow two native ad players.
All existing HTTP/start/playback/restore bounds remain in their original code.
"""
import json
import threading
import time
import xbmc

_LOCAL = threading.local()
_EXHIBIT_LOCK = threading.Lock()


def emit(event, **fields):
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is None:
        return
    row = dict(event=event, attempt=ctx['id'], thread=threading.current_thread().name, **fields)
    try:
        ctx['log']('[SmartAdsLifecycle] ' + json.dumps(row, sort_keys=True))
    except Exception:
        pass


def stage(state, **fields):
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None:
        ctx['state'] = state
    emit('state', state=state, **fields)


def remember_ad(url):
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None:
        ctx['ad_url'] = url
    stage('creative-selected')


def started():
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None:
        ctx['started'] = True
    stage('playing', native_started=True)


def note_restore():
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None:
        ctx['restore_requested'] = True
    stage('restoring')


def restore_once(callback, *args, **kwargs):
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None and ctx.get('restore_requested'):
        emit('duplicate-restore-rejected')
        return False
    note_restore()
    return callback(*args, **kwargs)


def fetch_result(category, **fields):
    ctx = getattr(_LOCAL, 'attempt', None)
    if ctx is not None and not (category == 'no-linear-creative' and ctx.get('network') in ('timeout', 'network-error', 'http-error')):
        ctx['network'] = category
    emit('fetch', category=category, **fields)


def classify(receipt):
    reason = str(receipt.get('motivo', ''))
    if (getattr(_LOCAL, 'attempt', None) or {}).get('network') == 'timeout':
        return 'timeout'
    if reason == 'concluido':
        return 'completed'
    if reason in ('sem-tag', 'vast-sem-criativo'):
        ctx = getattr(_LOCAL, 'attempt', None) or {}
        return 'failed' if ctx.get('network') in ('parse-error', 'network-error', 'http-error') else 'no-fill'
    if 'timeout' in reason or reason == 'falha-callback' or (getattr(_LOCAL, 'attempt', None) or {}).get('network') == 'timeout':
        return 'timeout'
    return 'failed'


def guarded_exhibit(vast, original, **kwargs):
    # Also serialize manual tests against normal ads. Never wait on mainthread
    # or start a second player merely because a second caller arrived.
    if not _EXHIBIT_LOCK.acquire(False):
        emit('duplicate-exhibit-rejected')
        return {'exibido': False, 'motivo': 'vast-ocupado', 'estado_final': 'failed'}
    manual = getattr(_LOCAL, 'attempt', None) is None
    if manual:
        _LOCAL.attempt = dict(id='manual', log=kwargs.get('log'), state='requesting')
    ctx = _LOCAL.attempt
    receipt = None
    state = kwargs.get('estado')
    try:
        if state is None:
            state = vast.estado_do_conteudo(log=kwargs.get('log'))
        kwargs['estado'] = state
        stage('requesting')
        receipt = original(**kwargs)
        return receipt
    except Exception as error:
        emit('exception', category=type(error).__name__)
        # Restore only this interrupted ad, not a newer user-selected stream.
        from vast_live import _matches
        ad = ctx.get('ad_url', '')
        try:
            playing = vast._player_tocando_video()
            current = vast._arquivo_atual()
            if state and not ctx.get('restore_requested') and (not playing or (ad and _matches(current, ad))):
                vast.restaurar(state, log=kwargs.get('log'), dormir=kwargs.get('dormir'), url_anuncio=ad)
        except Exception as recovery_error:
            emit('recovery-exception', category=type(recovery_error).__name__)
        receipt = {'exibido': bool(ctx.get('started')), 'motivo': 'excecao-vast', 'estado_final': 'failed'}
        return receipt
    finally:
        try:
            if receipt is not None:
                receipt['estado_final'] = classify(receipt)
                receipt['impressao_inicio_nativo'] = bool(ctx.get('started'))
                receipt['diagnostico_rede'] = ctx.get('network', 'not-observed')
                ctx['receipt'] = receipt
                stage(receipt['estado_final'], reason=receipt.get('motivo'), started=bool(ctx.get('started')))
        finally:
            _EXHIBIT_LOCK.release()
            if manual:
                _LOCAL.attempt = None


def launch(monitor, env, activity, log, initial):
    if not monitor._vast_lock.acquire(False):
        return False
    if monitor._em_vast:
        monitor._vast_lock.release()
        return False
    monitor._em_vast = True
    monitor._vast_sequence = getattr(monitor, '_vast_sequence', 0) + 1
    attempt = dict(id=monitor._vast_sequence, log=log, state='reserved', initial=initial)
    try:
        attempt['content_key'] = env['_chave_conteudo'](initial)
        if env['android']():
            worker = threading.Thread(target=run, args=(monitor, env, activity, log, initial, attempt),
                                      name='smarted-vast-preroll', daemon=True)
            monitor._vast_worker = worker
            worker.start()
            return True
        return run(monitor, env, activity, log, initial, attempt)
    except Exception:
        # Thread.start failure previously left _em_vast=True forever.
        monitor._em_vast = False
        monitor._vast_worker = None
        monitor._vast_lock.release()
        try:
            if log:
                log('[SmartAdsLifecycle] ' + json.dumps(dict(event='released', attempt=attempt['id'], final='failed', reason='thread-start-failed', em_vast=False, lock_held=False)))
        except Exception:
            pass
        try:
            env['ads_regra'].cancelar_anuncio()
        except Exception:
            pass
        return False


def run(monitor, env, activity, log, initial, attempt):
    _LOCAL.attempt = attempt
    displayed = False
    receipt = {}
    try:
        stage('reserved')
        displayed = bool(env['abrir_anuncio'](activity, log))
        receipt = attempt.get('receipt') or {'exibido': displayed, 'motivo': 'sem-recibo'}
        return displayed
    except Exception as error:
        receipt = {'exibido': False, 'motivo': 'excecao-ciclo'}
        emit('exception', category=type(error).__name__)
        return False
    finally:
        try:
            # Registration used to happen on worker launch BEFORE any creative
            # had started, racing worker cancellation/no-fill. Keep the same
            # per-content rules, but commit ONLY a real native start.
            with env['_LOCK_OPORTUNIDADE']:
                if attempt.get('started'):
                    env['ads_regra'].registrar_anuncio(attempt['content_key'], time.time())
                    env['ads_regra'].concluir_anuncio()
                else:
                    env['ads_regra'].cancelar_anuncio()
        except Exception as rule_error:
            emit('rule-cleanup-exception', category=type(rule_error).__name__)
        finally:
            # Never skip cleanup because rules, focus, log or restore raised.
            monitor._ate_ignorar_volta_vast = 0.0
            monitor._volta_vast_chave = ''
            if receipt.get('retomada_confirmada') and initial:
                try:
                    monitor._volta_vast_chave = env['_normalizar_caminho_chave'](initial)
                    if monitor._volta_vast_chave:
                        monitor._ate_ignorar_volta_vast = time.monotonic() + 18.0  # existing bound, consumed once
                except Exception:
                    pass
            monitor._em_vast = False
            monitor._vast_worker = None
            monitor._vast_lock.release()
            emit('released', final=receipt.get('estado_final', classify(receipt)),
                 em_vast=False, lock_held=False, restore_requested=bool(attempt.get('restore_requested')))
            _LOCAL.attempt = None
            try:
                if displayed:
                    monitor._garantir_player_tela_cheia()
                target = monitor._caminho() or initial
                if target:
                    monitor._vigiar_imagem(target)
            except Exception:
                pass


def initialize(monitor, rules, log=None):
    # Session flags persisted by the old reservation must not survive a fresh
    # monitor/app. Existing per-content cleanup; no new cooldown or SDK init.
    try:
        rules.cancelar_anuncio()
        rules.encerrar_conteudo()
    except Exception:
        pass
