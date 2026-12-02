"""Three Welcome APK actions, bound to the actual Dropbox file (no GitHub fallback).
Shared URL verified via connected Dropbox metadata and public preview. Never
embed the temporary 4-hour URL returned by Dropbox's API.
"""
import threading
import xbmc
import xbmcgui
import vip

PREVIEW = 'https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&dl=0'
DOWNLOAD = 'https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&dl=1'
_lock = threading.Lock()


def compartilhar():
    if vip._compartilhar_texto('Baixe o SMARTEDTV aqui: ' + PREVIEW):
        return True
    return vip.abrir_url(PREVIEW, 'Dropbox')


def baixar():
    return vip.abrir_url(DOWNLOAD, 'download do APK Dropbox')


def atualizar():
    if not _lock.acquire(False):
        return False
    def worker():
        try:
            path = vip.download_update(DOWNLOAD)  # existing streaming downloader
            if not path:
                xbmcgui.Dialog().notification('SMARTEDTV', 'Falha no download do Dropbox. Nada foi instalado.')
                return
            # Existing activity/provider/installer, with native package/version/
            # signing-certificate preflight for this action only. No ad SDK.
            xbmc.executebuiltin('StartAndroidActivity(smartedtv.full,smarted.dropbox.UPDATE,,,,,,,smartedtv.full.AtualizaActivity)')
        except Exception as error:
            xbmc.log('[WelcomeDropbox] update failed: ' + type(error).__name__, xbmc.LOGWARNING)
            xbmcgui.Dialog().notification('SMARTEDTV', 'Não foi possível atualizar pelo Dropbox.')
        finally:
            _lock.release()
    try:
        threading.Thread(target=worker, name='welcome-dropbox-update', daemon=True).start()
        return True
    except Exception:
        _lock.release()
        return False
