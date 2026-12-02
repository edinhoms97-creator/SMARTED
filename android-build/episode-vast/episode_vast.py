"""Episode-only recovery of missing VAST selection handoffs.
Uses the SAME selection_vast.handoff / _attempt as movies; no ad engine,
SDK, endpoint, tracking, device classifier, provider or update replacement.
"""
import hashlib
import sys
import threading
import time
import uuid
from urllib.parse import parse_qs, unquote_plus, urlsplit

OWNER = 'smarted.episode.vast.owner'
CATEGORIES = frozenset(('series', 'animes', 'desenhos', 'doramas', 'novelas'))
EPISODES = ('serie=', 'serie3=', 'seriecdn=', 'bunnycdn_episodes=',
            'resolver1_episodes=', 'resolver2_episodes=', 'resolver3_episodes=',
            'resolver4_episodes=', 'resolver5_episodes=', 'onedrive=', 'watch_later=',
            'novelas_play=', 'doramas_resolver1=')
EXCLUDED = ('#movies_list=', 'movie2=', 'moviecdn=', 'bunnycdn_mv=',
            'resolver1_mv=', 'resolver2_mv=', 'resolver3_mv=', 'resolver4_mv=', 'resolver5_mv=',
            'plutotv=', 'chresolver', 'plus_channel=', '#menu_canais', '#todoscanais')
_LOCK = threading.RLock()


def _params(route):
    try:
        parts = urlsplit(route or '')
        if parts.scheme != 'plugin' or parts.netloc != 'plugin.video.BrazucaPlay.Matrix':
            return None
        return parse_qs(parts.query, keep_blank_values=True)
    except (TypeError, ValueError):
        return None


def eligible(route, folder='', tvshow=''):
    """Require explicit episode provenance; never classify by HLS/MP4 extension."""
    params = _params(route)
    if not params or params.get('mode', [''])[0] != '16':
        return False
    value = unquote_plus(params.get('url', [''])[0])  # same read-only decode as provider
    if not value or value in ('here', 'stop', 'not found') or value.startswith(EXCLUDED):
        return False
    if value.startswith(EPISODES):
        return True
    try:
        if (urlsplit(value).hostname or '').lower() in ('animesonlinecc.to', 'www.animesonlinecc.to'):
            return True
    except ValueError:
        return False
    # Direct episode links must still have episode/show or category provenance.
    if tvshow:
        return True
    parent = _params(folder)
    if parent and parent.get('mode', [''])[0] in ('22', '25', '27', '28', '31'):
        return True
    try:
        outer = urlsplit(folder)
        query = parse_qs(outer.query)
        return (outer.scheme == 'plugin' and outer.netloc == 'plugin.video.smarted'
                and query.get('alvo', [''])[0] in CATEGORIES)
    except (TypeError, ValueError):
        return False


def _labels():
    import xbmc
    return (xbmc.getInfoLabel('Container.FolderPath') or '',
            xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or '')


def mark_resolved(token, args):
    """Stamp only a VAST episode already gated by the movie handoff.

    Called immediately before original native resolve, including failure/no-fill.
    Its absence identifies the bypass route, not another ad opportunity.
    """
    import smart_ads
    if not smart_ads.usar_vast():
        return  # Mobile arguments/ListItems and existing AdMob flow untouched.
    if len(sys.argv) < 3:
        return
    route = sys.argv[0] + sys.argv[2]
    if not eligible(route, *_labels()):
        return
    if args and hasattr(args[-1], 'setProperty'):
        args[-1].setProperty(OWNER, token)


def _current():
    import xbmc
    from vast_live import _matches
    try:
        if xbmc.getCondVisibility('VideoPlayer.Content(live)'):
            return None
        player = xbmc.Player()
        if not player.isPlayingVideo():
            return None
        item = player.getPlayingItem()
        path = player.getPlayingFile() or ''
        route = item.getProperty('original_listitem_url') or ''
        if not path or not eligible(route, *_labels()):
            return None
        # Kodi exposes GetDynPath through getPlayingFile, but GetPath through
        # ListItem. Some resolved items retain the exact original plugin URI.
        # Other mismatches (e.g. an ad callback with an old item) are rejected.
        if not _matches(path, item.getPath()) and item.getPath() != route:
            return None
        return {'path': path, 'route': route, 'item': item}
    except Exception:
        return None


def _log(monitor, message):
    log = getattr(monitor, 'log', None)
    if log:
        log('[EpisodeVAST] ' + message)  # no stream URLs/provider credentials


def on_av_started(monitor):
    """Only recover an explicit episode which bypassed the movie gate."""
    import smart_ads
    if not smart_ads.usar_vast() or smart_ads.vip_ativo():
        return False
    import selection_vast as gate
    observed = gate.identity()
    state = _current()
    if not state:
        return False
    token = state['item'].getProperty(OWNER)
    if token and gate.current(token):
        return True  # already attempted, or our automatic return; NEVER retry
    # A plugin re-resolution after our return may create a new ListItem.
    resume = (_params(state['route']) or {}).get('smarted_vast_resume', [''])[0]
    if resume and gate.current(resume):
        return True
    key = hashlib.sha256((state['route'] + '\0' + state['path']).encode('utf-8')).hexdigest()
    session = getattr(monitor, 'sessao', None)
    with _LOCK:
        previous = getattr(monitor, '_episode_vast_pending', None)
        if previous and previous['key'] == key and previous['session'] == session:
            return True  # duplicate AV callback is not a manual selection
        # Claim using begin's existing UUID/window/lock protocol, conditionally:
        # a late callback must not supersede a newer provider selection.
        with gate._identity():
            if gate.identity() != observed:
                return True
            now = _current()
            if not now or now['route'] != state['route'] or now['path'] != state['path']:
                return True
            token = uuid.uuid4().hex
            gate._window().setProperty(gate.CURRENT, token)
        state.update(key=key, session=session, token=token)
        monitor._episode_vast_pending = state
        try:
            worker = threading.Thread(target=_run, args=(monitor, state),
                                      name='episode-existing-vast-handoff', daemon=True)
            state['thread'] = worker
            worker.start()
        except Exception as error:
            state['finished'] = True
            _log(monitor, 'worker-failed=' + type(error).__name__)
        return True


def _run(monitor, state):
    import xbmc
    import selection_vast as gate
    from vast_live import _matches
    from live_return import capture
    abort = xbmc.Monitor()
    token = state['token']
    try:
        player = xbmc.Player()
        if not gate.current(token) or not _matches(player.getPlayingFile(), state['path']):
            return
        saved = capture({'caminho': state['path'], 'plugin_path': state['route']})
        # Drain the old episode player BEFORE entering the same gate as movies.
        player.stop()
        deadline = time.monotonic() + 6.0
        idle = 0
        while idle < 2 and time.monotonic() < deadline:
            if not gate.current(token) or abort.abortRequested():
                return
            xbmc.sleep(100)
            idle = 0 if player.isPlaying() else idle + 1
        if idle < 2:
            _log(monitor, 'episode-player-not-released; no parallel ad player')
            return
        def reopen():
            # handoff holds the existing selection lock here and already drained
            # its own ad in _attempt.finally. No simulated completion/seek/retry.
            if abort.abortRequested():
                return
            item = saved.get('item') or state['item']
            item.setProperty(OWNER, token)
            route = gate.resume_route(saved.get('route') or state['route'])
            playlist = xbmc.PlayList(xbmc.PLAYLIST_VIDEO)
            playlist.clear()
            playlist.add(route, item)
            player.play(playlist)
            _log(monitor, 'selected-episode-open-requested selection=' + token)
        _log(monitor, 'missing-handoff-recovered selection=' + token)
        gate.handoff(token, reopen, _smarted_repeat=False)
    except (gate.Superseded, SystemExit):
        _log(monitor, 'superseded; old episode not reopened')
    except Exception as error:
        _log(monitor, 'handoff-failed=' + type(error).__name__)
    finally:
        state['finished'] = True
