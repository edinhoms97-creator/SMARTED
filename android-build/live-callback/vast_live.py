"""Live-TV VAST session only. VOD continues through the original functions.

Kodi callbacks are consumed in their creator worker with xbmc.sleep. A real
onPlayBackEnded, NOT demux EOF, a percentage or elapsed time, authorizes complete.
Existing tracking sender, original media selector and recovery routes are reused.
"""
import json
import threading
import xbmc

_SESSION_LOCK = threading.Lock()


def _key(url):
    # Kodi URL header options are not part of getPlayingFile. Keep query tokens.
    return (url or '').split('|', 1)[0].strip()


def _matches(observed, requested):
    """Kodi GetDynPath may omit HTTP query options (confirmed native fixture).

    Never remove/change options from the playback/tracking URL. For identity,
    accept only an exact origin+path if Kodi omitted ALL query options. A runtime
    URL with different nonempty options is another stream. Ownership still
    requires this session's native AVStarted, not this comparison alone.
    """
    observed, requested = _key(observed), _key(requested)
    if not observed or not requested:
        return False
    return observed == requested or ('?' not in observed and observed == requested.split('?', 1)[0])


def _state():
    p = xbmc.Player()
    try:
        path = _key(p.getPlayingFile())
    except Exception:
        path = ''
    try:
        playing = bool(p.isPlayingVideo())
    except Exception:
        playing = False
    try:
        position = float(p.getTime())
    except Exception:
        position = 0.0
    return path, playing, position


def _live_event(log, event, **fields):
    if log:
        try:
            log('[SmartAdsLive] ' + json.dumps(dict(event=event, thread=threading.current_thread().name, **fields)))
        except Exception:
            pass


def _sleep(seconds):
    # Same intervals, different dispatcher: releases GIL and drains THIS worker.
    xbmc.sleep(max(1, int(round(seconds * 1000))))


def reproduzir_live(vast, anuncio, log=None, tempo_maximo=45, tocar=None, dormir=None):
    if not anuncio or not anuncio.get('url'):
        return {'exibido': False, 'motivo': 'sem-anuncio'}
    wait = dormir or _sleep
    expected = _key(anuncio['url'])
    events = anuncio.get('eventos') or {}
    start = vast._agora()
    fired = set()
    last_position = -1.0
    reason = 'nao-iniciou'
    started = False

    class LiveObserver(xbmc.Player):
        active = True
        owned = False
        ended = False
        stopped = False
        failed = False
        replaced = False

        def onAVStarted(self):
            path, playing, _ = _state()
            if self.active and _matches(path, expected) and playing:
                self.owned = True
                _live_event(log, 'ad-bound')
            elif self.owned and path and not _matches(path, expected):
                self.replaced = True

        def onPlayBackEnded(self):
            path, playing, _ = _state()
            # A delayed channel callback while the ad is playing is not its end.
            if self.active and self.owned and not self.replaced and not playing and (not path or _matches(path, expected)):
                self.ended = True
                _live_event(log, 'ad-native-ended')
            else:
                _live_event(log, 'foreign-ended-ignored')

        def onPlayBackStopped(self):
            path, _, _ = _state()
            if self.active and self.owned:
                if path and not _matches(path, expected):
                    self.replaced = True
                else:
                    self.stopped = True

        def onPlayBackError(self):
            if self.active:
                self.failed = True

    observer = LiveObserver()
    try:
        if not (tocar or vast._tocar)(anuncio['url'], log):
            reason = 'player-recusou'
        else:
            deadline = vast._agora() + vast.ESPERA_INICIO
            while vast._agora() < deadline and not observer.owned and not observer.failed:
                wait(.1)
            if observer.owned:
                started = True
                start = vast._agora()
                progress_at = start
                missing_at = None
                no_frame_at = None
                vast._vast_tracking_send(anuncio, 'impression', anuncio.get('impressao') or [])
                for event in ('start', 'creativeView'):
                    vast._vast_tracking_send(anuncio, event, events.get(event) or [])
                fired.add('start')
                reason = 'timeout-anuncio'
                while vast._agora() - start < tempo_maximo:
                    # Drain native callbacks before classifying a missing player.
                    wait(.1)
                    if observer.replaced:
                        reason = 'conteudo-substituido'
                        break
                    if observer.ended:
                        reason = 'concluido'
                        break
                    if observer.failed:
                        reason = 'erro-player'
                        break
                    if observer.stopped:
                        reason = 'pulado'
                        break
                    now = vast._agora()
                    path, playing, position = _state()
                    if path and not _matches(path, expected):
                        reason = 'conteudo-substituido'
                        break
                    if not playing:
                        missing_at = now if missing_at is None else missing_at
                        # Original stall bound, not a new/inflated watchdog. EOF
                        # alone cannot complete; allow the native terminal event.
                        if now - missing_at >= min(float(vast.TEMPO_TRAVAMENTO_ANUNCIO), float(tempo_maximo)):
                            reason = 'falha-callback'
                            break
                        continue
                    missing_at = None
                    if not _matches(path, expected):
                        continue
                    vast._garantir_tela_cheia()
                    if vast._audio_sem_quadro_video():
                        no_frame_at = now if no_frame_at is None else no_frame_at
                        if now - no_frame_at >= vast.TEMPO_TELA_PRETA_AUDIO:
                            vast._desligar_surface_tela_preta(log=log)
                            reason = 'tela-preta-sem-quadro'
                            break
                    else:
                        no_frame_at = None
                    _, native_duration = vast._posicao_e_duracao()
                    duration = native_duration or anuncio.get('duracao') or 0
                    vast._vast_tracking_progress(anuncio, position, duration)
                    if position > last_position + .01:
                        last_position, progress_at = position, now
                    elif now - progress_at >= min(float(vast.TEMPO_TRAVAMENTO_ANUNCIO), 12.0):
                        reason = 'travamento'
                        break
                    if duration > 0:
                        for event, threshold in (('firstQuartile', .25), ('midpoint', .5), ('thirdQuartile', .75)):
                            if position / duration >= threshold and event not in fired:
                                vast._vast_tracking_send(anuncio, event, events.get(event) or [], position=position)
                                fired.add(event)
            elif observer.failed:
                reason = 'erro-player'
        if reason == 'concluido':
            vast._vast_tracking_send(anuncio, 'complete', events.get('complete') or [], position=last_position)
            fired.add('complete')
        elif reason == 'pulado':
            vast._vast_tracking_send(anuncio, 'skip', events.get('skip') or [], position=last_position)
            fired.add('skip')
        else:
            vast._vast_tracking_send(anuncio, 'error', list(anuncio.get('errors') or []) + list(events.get('error') or []), error_code=405)
        _live_event(log, 'ad-terminal', reason=reason, native_ended=observer.ended)
        return {'exibido': started, 'motivo': reason, 'segundos': round(vast._agora() - start, 1),
                'eventos': sorted(fired), 'precisa_restaurar': reason != 'conteudo-substituido',
                'url_anuncio': anuncio['url'], 'live_native_end_confirmed': observer.ended}
    finally:
        observer.active = False


def exibir_e_devolver_live(vast, estado, log=None, tag='', altura_tela=0,
                           tempo_maximo=45, baixar_tag=None, tocar=None, dormir=None):
    # Existing monitor already serializes normal cycles. This also rejects a
    # duplicate manual invocation instead of blocking Kodi's application thread.
    if threading.current_thread() is threading.main_thread():
        _live_event(log, 'mainthread-live-refused')
        return {'exibido': False, 'motivo': 'live-requer-worker', 'precisa_restaurar': False}
    if not _SESSION_LOCK.acquire(False):
        return {'exibido': False, 'motivo': 'live-ocupado', 'precisa_restaurar': False}
    try:
        def play(ad, **kwargs):
            return reproduzir_live(vast, ad, **kwargs)
        receipt = vast.exibir(log=log, tag=tag, altura_tela=altura_tela,
                             tempo_maximo=tempo_maximo, baixar_tag=baixar_tag,
                             tocar=tocar, dormir=dormir, _reproduzir_live=play)
        # Never clobber an unrelated user-selected stream. Real failures and
        # original timeout still recover, without fabricating complete.
        if receipt.get('motivo') != 'conteudo-substituido' and (receipt.get('exibido') or receipt.get('precisa_restaurar') or not vast._player_tocando_video()):
            _live_event(log, 'restore-once', reason=receipt.get('motivo'))
            confirmed = vast.restaurar(estado, log=log, dormir=dormir or _sleep,
                                      url_anuncio=receipt.get('url_anuncio', ''))
            targets = {_key(p) for p in vast._candidatos_restauracao(estado)}
            # Original live restoration only enqueues PlayMedia and may return
            # while the ad is still current (native evidence). Observe once,
            # without reissuing playback, within original restaurar's 20s bound.
            deadline = vast._agora() + 20.0
            confirmed = False
            while vast._agora() < deadline:
                path, playing, _ = _state()
                if playing and any(_matches(path, target) for target in targets) and not _matches(path, receipt.get('url_anuncio', '')):
                    confirmed = True
                    break
                if path and not _matches(path, receipt.get('url_anuncio', '')) and not any(_matches(path, target) for target in targets):
                    break  # Do not overwrite/wait for a user-selected stream.
                (dormir or _sleep)(.1)
            receipt['conteudo_devolvido'] = confirmed
            receipt['retomada_confirmada'] = confirmed
        return receipt
    finally:
        _SESSION_LOCK.release()
