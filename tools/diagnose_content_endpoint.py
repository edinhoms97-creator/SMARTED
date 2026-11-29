#!/usr/bin/env python3
"""Read-only native DNS / TLS diagnosis of already known content endpoints."""
import importlib.util,json,socket,sys,time
from pathlib import Path
import requests
sys.path.insert(0,str(Path(__file__).resolve().parent))
from inspect_content_links import transfer
spec=importlib.util.spec_from_file_location('scoped_content_network',Path(__file__).resolve().parent.parent/'android-build/content-links/content_network.py')
n=importlib.util.module_from_spec(spec);spec.loader.exec_module(n)
report={'kind':'real-runner-DNS-HTTPS-not-phone','hosts':{}}
for host in ('www.overflix.download','www.overflix.living'):
    row={};report['hosts'][host]=row
    for mode,lookup in (('native',lambda:sorted({r[4][0] for r in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)})),('https_dns',lambda:n._https_dns(host))):
        start=time.monotonic()
        try:row[mode]={'addresses':lookup()}
        except Exception as e:row[mode]={'error':type(e).__name__,'errno':getattr(e,'errno',None)}
        row[mode]['elapsed']=round(time.monotonic()-start,3)
    for mode,session in (('native',requests.Session()),('content_scoped',n.prepare_session(requests.Session()))):
        start=time.monotonic()
        try:
            r=session.get('https://'+host+'/',timeout=(4,6));row[mode+'_https']={'status':r.status_code,'final_host':requests.utils.urlparse(r.url).hostname,'bytes':len(r.content)}
        except Exception as e:row[mode+'_https']={'error':type(e).__name__}
        row[mode+'_https']['elapsed']=round(time.monotonic()-start,3);session.close()
transfer('Content current endpoint diagnosis',report)
