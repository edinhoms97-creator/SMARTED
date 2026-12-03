#!/usr/bin/env python3
"""Fixture transport tests, not Kodi/native playback evidence."""
import functools,http.client,tempfile,threading,unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from kodi_lab_http import FixtureHandler

class Quiet(FixtureHandler):
    def log_message(self,*args):pass

class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();Path(self.temp.name,'ad.mp4').write_bytes(b'0123456789')
        self.server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=self.temp.name))
        self.thread=threading.Thread(target=self.server.serve_forever);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,method,target,headers=None):
        c=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=2)
        c.request(method,target,headers=headers or {});r=c.getresponse();result=(r.status,dict(r.getheaders()),r.read());c.close();return result
    def test_actual_absolute_form_mp4_no_longer_404(self):
        status,headers,data=self.request('GET','http://10.0.2.2:18765/ad.mp4?cycle=live-1')
        self.assertEqual((status,data),(200,b'0123456789'));self.assertEqual(headers['Content-Type'],'video/mp4')
    def test_absolute_head(self):
        status,headers,data=self.request('HEAD','http://10.0.2.2:18765/ad.mp4?cycle=vod-before')
        self.assertEqual((status,data),(200,b''));self.assertEqual(headers['Content-Length'],'10')
    def test_origin_form_and_ranges_for_vod_seek(self):
        for header,expected in [('bytes=2-5',b'2345'),('bytes=7-',b'789'),('bytes=-2',b'89')]:
            status,headers,data=self.request('GET','/ad.mp4',{'Range':header})
            self.assertEqual((status,data),(206,expected));self.assertIn('Content-Range',headers)
        self.assertEqual(self.request('GET','/ad.mp4',{'Range':'bytes=99-'})[0],416)
    def test_not_a_forward_proxy(self):
        self.assertEqual(self.request('GET','http://example.org/ad.mp4')[0],403)
    def test_missing_file_not_fabricated(self):
        self.assertEqual(self.request('GET','/missing.mp4')[0],404)
if __name__=='__main__':unittest.main()
