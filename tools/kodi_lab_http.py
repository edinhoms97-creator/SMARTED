"""Disposable fixture server: accept HTTP absolute-form and single byte ranges.

No proxying, forwarding or app network configuration changes. Only serves files
from the supplied fixture directory. Supporting ranges permits Kodi's VOD seek.
"""
import os,re
from http.server import SimpleHTTPRequestHandler
from urllib.parse import urlsplit


class FixtureHandler(SimpleHTTPRequestHandler):
    def parse_request(self):
        if not super().parse_request():return False
        target=urlsplit(self.path)
        if target.scheme:
            if target.scheme!='http' or target.netloc not in ('10.0.2.2:18765','127.0.0.1:18765'):
                self.send_error(403,'Not a fixture authority');return False
            self.path=target.path or '/'
            if target.query:self.path+='?'+target.query
        return True

    def send_head(self):
        self._remaining=None
        path=self.translate_path(self.path)
        if os.path.isdir(path):
            self.send_error(403,'No fixture directory listings');return None
        try:f=open(path,'rb')
        except OSError:self.send_error(404,'File not found');return None
        stat=os.fstat(f.fileno());size=stat.st_size
        header=self.headers.get('Range')
        start,end=0,size-1
        if header:
            match=re.fullmatch(r'bytes=(\d*)-(\d*)',header)
            if not match or not any(match.groups()):
                f.close();self.send_error(400,'Single byte range required');return None
            a,b=match.groups()
            if a:start=int(a);end=min(int(b),size-1) if b else size-1
            else:start=max(0,size-int(b))
            if start>=size or start>end:
                f.close();self.send_response(416);self.send_header('Content-Range','bytes */%d'%size);self.send_header('Content-Length','0');self.end_headers();return None
        self.send_response(206 if header else 200)
        self.send_header('Content-Type',self.guess_type(path))
        self.send_header('Accept-Ranges','bytes')
        if header:self.send_header('Content-Range','bytes %d-%d/%d'%(start,end,size))
        self.send_header('Content-Length',str(end-start+1))
        self.send_header('Last-Modified',self.date_time_string(stat.st_mtime));self.end_headers()
        f.seek(start);self._remaining=end-start+1
        return f

    def copyfile(self,source,outputfile):
        remaining=self._remaining
        while remaining:
            data=source.read(min(65536,remaining))
            if not data:break
            try:outputfile.write(data)
            except (BrokenPipeError,ConnectionResetError):break
            remaining-=len(data)
