"""Fresh channel OPEN after an already completed live VAST, not ad execution.
Only in-memory channel metadata is retained. No seek, retries, tracking, network
URL editing, global ad switch or UI changes. Kodi mainthread only runs the tiny
operation gate; all teardown/open/confirmation waits stay on the VAST worker.
"""
import hashlib
import re
import threading
import time
import uuid
import xbmc

_LOCK = threading.RLock()


def _matches(actual, requested):
    from vast_live import _matches as matches
    return matches(actual, requested)


def _path():
    try:
        return xbmc.Player().getPlayingFile() or ''
    except Exception:
        return ''


def _playing():
    try:
        return xbmc.Player().isPlayingVideo()
    except Exception:
        return False


def _busy():
    try:
        return bool(xbmc.Player().isPlaying())
    except Exception:
        return _playing()


def _log(log, event, **fields):
    if log:
        # Do not publish provider tokens, query strings or header values.
        import json
        log('[SmartAdsLiveReopen] ' + json.dumps(dict(event=event, **fields)))


def _error_text(error):
    return re.sub(r'(?:https?|plugin)://\S+', '<url-redacted>', str(error))[:400]


def capture(estado, log=None):
    """Before ad playback, copy the CURRENT channel's full native ListItem.

    getPlayingFile/GetDynPath can lose the query. The selected playlist item
    retains original URL tokens, pipe headers, inputstream and resolver props.
    Never take a playlist neighbour, last history item or a guessed endpoint.
    """
    saved = dict(estado or {})
    current = saved.get('caminho') or _path()
    item = None
    try:
        playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
        position = playlist.getposition()
        if position >= 0:
            selected = playlist[position]
            if _matches(current, selected.getPath()):
                item = selected
    except Exception:
        pass
    if item is None:
        try:
            selected = xbmc.Player().getPlayingItem()  # Kodi returns a copy
            if _matches(current, selected.getPath()):
                item = selected
        except Exception:
            pass
    route = item.getPath() if item is not None else ''
    # Keep the full ORIGINAL URL from labels if the native dynamic path lost
    # its options. Do not follow/rewrite proxies or strip headers/tokens.
    labelled = saved.get('plugin_path') or ''
    if not route:
        route = labelled if labelled and _matches(current, labelled) else current
    resolver = ''
    if item is not None:
        try:
            original = item.getProperty('original_listitem_url') or ''
            if original.startswith('plugin://'):
                resolver = original
        except Exception:
            pass
    if labelled.startswith('plugin://'):
        resolver = labelled
    # A real original provider route can recreate its expired transport. Do
    # not invent mode/params, substitute hosts or reuse cached proxy sessions.
    if resolver:
        route = resolver
    saved.update(route=route, item=item, original_path=current, resolver=bool(resolver))
    _log(log, 'channel-captured', source='original-provider-route' if resolver else ('selected-listitem' if item is not None else 'original-state'),
         route_sha256=hashlib.sha256(route.encode()).hexdigest(), listitem_retained=item is not None)
    return saved


def _monitor():
    import smart_ads
    return smart_ads.monitor()


def _belongs(path, op):
    if path and any(_matches(path, target) for target in list(op['targets'])):
        return True
    if op.get('resolver'):
        try:
            item = xbmc.Player().getPlayingItem()
            return item.getProperty('Smarted.LiveReopen.Operation') == op['id'] or item.getProperty('original_listitem_url') == op['resolver']
        except Exception:
            pass
    return False


def monitor_event(monitor, event):
    """One OPEN operation, not a time-based skip/ad-frequency policy.

    Started/AVStarted for THIS open are one operation. Once a later native
    Started arrives the token is retired, even for the very same channel URL.
    Delayed ad terminal callbacks cannot clear a currently playing reopened
    channel. No token => the original monitor executes byte-for-byte as before.
    """
    with _LOCK:
        op = getattr(monitor, '_live_reopen_token', None)
        if op is None:
            return False
        path = _path()
        matches = bool(path and _belongs(path, op))
        if event == 'started':
            if op['phase'] == 'armed' and (matches or not path):
                op['phase'] = 'started'
                return True
            monitor._live_reopen_token = None
            return False  # later channel open always uses normal ad rules
        if event == 'av':
            if op['phase'] in ('started', 'consumed') and _playing() and matches:
                op['phase'] = 'consumed'
                monitor.ultimo_caminho = path
                return True
            if path and not matches and not op['resolver']:
                monitor._live_reopen_token = None
            return False
        if event == 'terminal':
            return op['phase'] == 'consumed' and matches and _playing()
        return False


def reopen(saved, ad_url, log=None, dormir=None, agora=None):
    """One teardown, one NEW one-item playlist, one play call, verified video.

    Called only AFTER original reproduzir_live returned genuine ended/complete;
    its observer was deactivated in its existing finally. Failure stays failure.
    """
    wait = dormir or (lambda seconds: xbmc.sleep(max(1, int(seconds * 1000))))
    now = agora or time.monotonic
    monitor = None
    observer = None
    operation = None
    stage = 'preflight'
    confirmed = False
    if threading.current_thread() is threading.main_thread():
        _log(log, 'failed', stage=stage, error='fresh-open-requires-worker')
        return False
    route = saved.get('route') or ''
    if not route:
        _log(log, 'failed', stage=stage, error='original-channel-route-absent')
        return False
    try:
        path = _path()
        if _busy() and path and not _matches(path, ad_url):
            _log(log, 'cancelled', stage=stage, error='user-selected-another-stream')
            return False
        stage = 'release-ad'
        xbmc.Player().stop()
        deadline = now() + 6.0  # existing live stall bound, teardown only
        idle_samples = 0
        while now() < deadline and idle_samples < 2:
            wait(.1)  # allow native Stop/Ended queues to drain before NEW open
            idle_samples = 0 if _busy() else idle_samples + 1
        if idle_samples < 2:
            _log(log, 'failed', stage=stage, error='native-player-did-not-release')
            return False
        _log(log, 'ad-released')
        targets = {saved.get('original_path') or '', route}
        operation = {'targets': targets, 'phase': 'armed', 'resolver': route if saved.get('resolver') else '', 'id': uuid.uuid4().hex}
        monitor = _monitor()
        if monitor is None:
            _log(log, 'failed', stage='arm-operation', error='original-ad-monitor-absent')
            return False
        with _LOCK:
            monitor._live_reopen_token = operation
            # Suppress the legacy 18s WINDOW for this operation only, not a
            # change to frequency. The native Started/AV pair owns the token.
            monitor._live_reopen_window_handled = True
        class ChannelObserver(xbmc.Player):
            active = True
            av = False
            error = False
            bound = ''
            def onAVStarted(self):
                if not self.active or not _playing():
                    return
                path = _path()
                if _belongs(path, operation):
                    self.av, self.bound = True, path
                    with _LOCK:
                        targets.add(path)
            def onPlayBackError(self):
                if self.active:
                    self.error = True
                    _log(log, 'native-playback-error', stage='new-channel-open', error='Kodi.onPlayBackError; see native Kodi demux/transport log for detailed cause')
        observer = ChannelObserver()
        stage = 'new-channel-open'
        item = saved.get('item')
        if item is None:
            import xbmcgui
            item = xbmcgui.ListItem(path=route)
        item.setProperty('Smarted.LiveReopen.Operation', operation['id'])
        # Fresh LIVE edge only. Do not seek/reuse the old channel position.
        for name in ('StartOffset', 'ResumeTime', 'TotalTime', 'StartPercent'):
            item.setProperty(name, '0')
        playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
        playlist.clear()
        playlist.add(route, item)
        player = xbmc.Player()  # new facade; native Open creates a new player
        _log(log, 'new-play-request', entries=1, mechanism='Player.play(new-playlist)')
        player.play(playlist)  # EXACTLY ONE channel play call, no fallback retry
        stage = 'confirm-video'
        deadline = now() + 20.0  # original channel restoration bound
        first_position = None
        while now() < deadline:
            wait(.1)
            if observer.error:
                return False
            path = _path()
            if observer.av and _playing() and _matches(path, observer.bound):
                position = float(player.getTime())
                width = float(xbmc.getInfoLabel('Player.Process(videowidth)') or 0)
                codec = xbmc.getInfoLabel('Player.Process(videocodec)') or ''
                if first_position is None:
                    first_position = position
                if width > 0 and codec and position - first_position >= .5:
                    _log(log, 'channel-video-confirmed', native_av_started=True, width=width, codec=codec, progress=round(position-first_position, 3))
                    confirmed = True
                    return True
            elif path and not _belongs(path, operation):
                _log(log, 'cancelled', stage=stage, error='user-selected-another-stream')
                return False
        _log(log, 'failed', stage=stage, error='no-native-av-video-and-progress-within-original-20s-bound')
        return False
    except Exception as error:
        _log(log, 'failed', stage=stage, error=type(error).__name__, detail=_error_text(error))
        return False
    finally:
        if observer is not None:
            observer.active = False
        # Failed/unfinished operations must not suppress a future user action.
        if monitor is not None and operation is not None:
            with _LOCK:
                if getattr(monitor, '_live_reopen_token', None) is operation and not confirmed:
                    monitor._live_reopen_token = None
