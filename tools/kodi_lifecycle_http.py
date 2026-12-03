"""Lab route aliases MUST work for HEAD, GET and byte ranges alike.
No proxy/network configuration or production transport changes.
"""
from urllib.parse import urlsplit
from kodi_lab_http import FixtureHandler


class LifecycleFixtureHandler(FixtureHandler):
    def send_head(self):
        original = self.path
        parsed = urlsplit(original)
        if parsed.path.startswith('/case/'):
            filename = parsed.path.rsplit('/', 1)[-1]
            if filename:
                self.path = '/content.mp4' if filename == 'vod.mp4' else '/' + filename
        try:
            return super().send_head()
        finally:
            self.path = original
