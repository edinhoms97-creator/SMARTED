"""Selection orchestration, not an ad engine or player.

Each resolver invocation owns a UUID. A process-wide flock serializes the
existing VAST engine across Kodi Python interpreters. Window properties carry
identity only (no URLs/tokens). New selections supersede old workers; callbacks
never create selections. Original resolver arguments/ListItems are forwarded.
"""
import contextlib
import fcntl
import os
import threading
import uuid
import xbmc
import xbmcgui
import xbmcvfs

CURRENT = 'smarted.vast.selection.current'
PHASE = 'smarted.vast.selection.phase'
_ATTEMPTED = set()


def _directory():
    path = xbmcvfs.translatePath('special://profile/addon_data/service.smarted.bootstrap')
    os.makedirs(path, exist_ok=True)
    return path


@contextlib.contextmanager
def _identity():
    with open(os.path.join(_directory(), 'selection-identity.lock'), 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


class Superseded(Exception):
    pass


def _window():
    return xbmcgui.Window(10000)


def begin():
    import sys
    from urllib.parse import parse_qs
    query = sys.argv[2] if len(sys.argv) > 2 else ''
    resume = parse_qs(query.lstrip('?')).get('smarted_vast_resume', [''])[0]
    if resume:
        _ATTEMPTED.add(resume)
        return resume  # Stale resume cannot hand off or open an ad.
    token = uuid.uuid4().hex
    with _identity():
        _window().setProperty(CURRENT, token)
    return token


def identity():
    return _window().getProperty(CURRENT)


def current(token):
    return bool(token and _window().getProperty(CURRENT) == token)


def _check(token):
    if not current(token) or xbmc.Monitor().abortRequested():
        raise Superseded()


def _phase(token, value):
    # Only diagnostics; eligibility never depends on this property.
    with _identity():
        if current(token):
            _window().setProperty(PHASE, token + ':' + value)


def _log(message, level=None):
    xbmc.log('[SmartedSelection] ' + message, level if level is not None else xbmc.LOGINFO)


@contextlib.contextmanager
def _serial(token):
    directory = _directory()
    with open(os.path.join(directory, 'selection-vast.lock'), 'a') as lock:
        while True:
            _check(token)
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                xbmc.sleep(50)
        try:
            _check(token)
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def _attempt(token):
    import smart_ads
    import ads_vast as vast
    from vast_live import reproduzir_live, _matches
    if smart_ads.vip_ativo():
        return  # Existing VIP exemption remains authoritative.
    _phase(token, 'request')
    _log('selection=' + token + ' request')
    ad_path = ['']

    def download(url):
        _check(token)
        data = vast.baixar(url)
        _check(token)
        return data

    def wait(seconds):
        _check(token)
        xbmc.sleep(max(1, int(seconds * 1000)))
        _check(token)

    def play(url, log=None):
        _check(token)
        ad_path[0] = url
        _phase(token, 'ad')
        return vast._tocar(url, log)

    def reproduce(ad, **kwargs):
        _check(token)
        # Reuse the original native AVStarted/Ended-bound linear-ad observer
        # for both kinds of selection. Do not capture/restore the OLD content:
        # the selected item has not been handed to Kodi yet.
        return reproduzir_live(vast, ad, **kwargs)

    try:
        tag = vast.tag_configurada(smart_ads.VAST_TAG_PADRAO)
        try:
            height = int(float(xbmc.getInfoLabel('System.ScreenHeight') or 0))
        except Exception:
            height = 0
        receipt = vast.exibir(log=_log, tag=tag, altura_tela=height, baixar_tag=download,
                              tocar=play, dormir=wait, _reproduzir_live=reproduce)
        _check(token)
        _log('selection=' + token + ' terminal=' + str(receipt.get('motivo')))
    finally:
        # Still inside the serial lock. Never stop another user-selected path,
        # and never mark completion/consumption just because a request ended.
        if ad_path[0]:
            p = xbmc.Player()
            try:
                if _matches(p.getPlayingFile(), ad_path[0]):
                    p.stop()
            except Exception:
                pass


def handoff(token, native, *args, **kwargs):
    """Before the ORIGINAL play/resolve call, exactly one attempt per selection.

    Kodi observer callbacks must be pumped in their creating worker. Join does
    not move the native content handoff off the original resolver thread.
    """
    repeat = kwargs.pop('_smarted_repeat', None)
    result = []
    def worker():
        try:
            with _serial(token):
                _check(token)
                try:
                    if token not in _ATTEMPTED:
                        _ATTEMPTED.add(token)
                        _attempt(token)
                except Superseded:
                    raise
                except Exception as error:
                    _log('selection=' + token + ' failure=' + type(error).__name__)
                _check(token)
                result.append(True)
        except Superseded:
            pass
        except Exception as error:
            # Fail open only for the still-current selection, never an old one.
            _log('selection=' + token + ' gate-failure=' + type(error).__name__)
            if current(token):
                result.append(True)
    thread = threading.Thread(target=worker, name='smarted-selection-vast', daemon=True)
    try:
        thread.start()
    except Exception as error:
        _log('selection=' + token + ' worker-failure=' + type(error).__name__)
        if current(token):
            result.append(True)
    else:
        while thread.is_alive():
            thread.join(.05)
    with _identity():
        if result and current(token):
            _window().setProperty(PHASE, token + ':content')
            if repeat is not None:
                xbmc.executebuiltin('PlayerControl(RepeatOne)' if repeat else 'PlayerControl(RepeatOff)')
            return native(*args, **kwargs)
    raise SystemExit()  # An obsolete resolver must not run post-play side effects.


def content_active():
    token = _window().getProperty(CURRENT)
    return bool(token and _window().getProperty(PHASE) == token + ':content')


def resume_route(route):
    """Only internal plugin re-resolution gets explicit provenance metadata.

    Media URLs, existing query values, pipe headers and ListItems are untouched.
    A new explicit selection never calls this helper, even for the same URL.
    """
    if not route.startswith('plugin://'):
        return route
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit(route)
    token = _window().getProperty(CURRENT)
    if not token:
        return route
    # Preserve original query bytes, add only the internal resolver marker.
    # Drop an older marker if a reconnect itself reconnects.
    query = '&'.join(p for p in parts.query.split('&') if not p.startswith('smarted_vast_resume='))
    query += ('&' if query else '') + 'smarted_vast_resume=' + token
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def install_provider():
    """Upgrade an already-seeded exact reference, atomically and hash-pinned.

    APK asset updates alone do not replace an existing Kodi profile. Do not
    overwrite third-party addon revisions or local modifications.
    """
    import hashlib
    from pathlib import Path
    import json
    import zipfile
    manifest = json.loads(Path(__file__).with_name('selection-providers.json').read_text())
    target = Path(xbmcvfs.translatePath('special://home/addons/plugin.video.BrazucaPlay.Matrix/default.py'))
    if not target.exists():
        return  # Fresh extraction uses the patched seed/package.
    old = hashlib.sha256(target.read_bytes()).hexdigest()
    if old in manifest.values():
        return
    if old not in manifest:
        _log('provider-upgrade-refused-unknown-hash', xbmc.LOGWARNING)
        return
    with zipfile.ZipFile(str(Path(__file__).with_name('selection-providers.zip'))) as bundle:
        payload = bundle.read(old + '.py')
    if hashlib.sha256(payload).hexdigest() != manifest[old]:
        raise ValueError('selection provider payload hash mismatch')
    temporary = target.with_name('default.py.selection-new')
    temporary.write_bytes(payload)
    os.replace(str(temporary), str(target))
    _log('provider-selection-upgrade-installed')


def owned_action(token, action):
    """Atomic against begin(): late automatic actions cannot touch a new selection."""
    with _identity():
        if not current(token):
            return False
        return action()
