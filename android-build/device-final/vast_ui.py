"""Presentation-only busy-dialog suppression; no player/tracking/timing changes."""
import contextlib
import uuid
import xbmc
import xbmcgui

PROPERTY = 'smarted.vast.busy.hidden'


def _close_loading():
    for dialog in ('busydialog', 'busydialognocancel'):
        try:
            if xbmc.getCondVisibility('Window.IsActive(%s)' % dialog):
                xbmc.executebuiltin('Dialog.Close(%s,true)' % dialog)
        except Exception:
            pass  # Presentation errors never change the ad/return contract.


def busy_wait(wait):
    def pump(seconds):
        result = wait(seconds)  # Preserve native callback pump and exact interval.
        try:
            if xbmcgui.Window(10000).getProperty(PROPERTY):
                _close_loading()
        except Exception:
            pass
        return result
    return pump


@contextlib.contextmanager
def without_busy():
    window = None
    owner = uuid.uuid4().hex
    try:
        window = xbmcgui.Window(10000)
        window.setProperty(PROPERTY, owner)
        _close_loading()
    except Exception:
        pass
    try:
        yield
    finally:
        # Return to NORMAL Kodi loading; never force a spinner over content.
        # A stale session may not clear the new ad's presentation state.
        try:
            if window is not None and window.getProperty(PROPERTY) == owner:
                window.clearProperty(PROPERTY)
        except Exception:
            pass
