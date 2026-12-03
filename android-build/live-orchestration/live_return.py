"""Fresh channel OPEN after an already completed live VAST, not ad execution.
Only in-memory channel metadata is retained. No seek, retries, tracking, network
URL editing, global ad switch or UI changes. No hooks in shared monitor callbacks. The ORIGINAL _em_vast lifecycle already
covers this worker until reopen returns. No new skip token or frequency window.
"""
import hashlib
import re
import threading
import time
import xbmc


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
        try:
            log('[SmartAdsLiveReturn] ' + json.dumps(dict(event=event, **fields)))
        except Exception:
            pass  # logging must not prevent requesting/displaying an ad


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
    try:
        route = item.getPath() if item is not None else ''
    except Exception:
        item, route = None, ''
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


def _belongs(path, targets, resolver):
    if path and any(_matches(path, target) for target in targets):
        return True
    if resolver:
        try:
            return xbmc.Player().getPlayingItem().getProperty('original_listitem_url') == resolver
        except Exception:
            pass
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
    stage = 'preflight'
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
        resolver = route if saved.get('resolver') else ''
        monitor = _monitor()
        # Do NOT replace monitor methods, update ad/session globals, change
        # its key/window, or create another suppression policy. The normal
        # original _ciclo_vast is still in abrir_anuncio, with _em_vast True.
        if monitor is None or not getattr(monitor, '_em_vast', False):
            _log(log, 'failed', stage='operation-lifetime', error='original-vast-cycle-not-active')
            return False
        class ChannelObserver(xbmc.Player):
            active = True
            av = False
            error = False
            bound = ''
            def onAVStarted(self):
                if not self.active or not _playing():
                    return
                path = _path()
                if _belongs(path, targets, resolver):
                    self.av, self.bound = True, path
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
                codec_label = 'VideoPlayer.VideoCodec'
                codec = xbmc.getInfoLabel(codec_label) or ''
                if codec == codec_label:
                    codec = ''
                if first_position is None:
                    first_position = position
                if width > 0 and position - first_position >= .5:
                    _log(log, 'channel-video-confirmed', native_av_started=True, width=width, codec=codec, progress=round(position-first_position, 3))
                    return True
            elif path and not _belongs(path, targets, resolver):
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
        # Nothing to retire: no skip token, no mutated shared monitor state.
        # Its original finally/_em_vast/return window remain exactly intact.
