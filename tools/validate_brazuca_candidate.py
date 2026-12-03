#!/usr/bin/env python3
"""Candidate live metadata requests only. No ad/player calls, native Requests."""
import argparse,ast,hashlib,json,re,time,zipfile
from pathlib import Path
from urllib.parse import urljoin,urlparse
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from patch_brazuca_resolver import ENTRY,unpack
from test_brazuca_resolver import environment
from inspect_content_links import transfer


def main():
    p=argparse.ArgumentParser();p.add_argument('apk',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    with zipfile.ZipFile(a.apk) as z:source,_=unpack(z.read(ENTRY).decode())
    env,dialogs=environment(source);tree=ast.parse(source)
    env.update(HTTPAdapter=HTTPAdapter,Retry=Retry)
    import base64
    env['base64']=base64
    # Function definitions only, never import addon initialization/router/player.
    defs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('create_retry_session','update_dict','overflix_domain')]
    exec(compile(ast.Module(body=defs,type_ignores=[]),'<exact-metadata-helpers>','exec'),env)
    for n in tree.body:
        if isinstance(n,ast.Assign):
            for t in n.targets:
                if isinstance(t,ast.Name) and t.id in ('useragent','sec_ch_ua','OVERFLIXTV_HOST','TIMEOUT_DEFAULT'):
                    try:env[t.id]=ast.literal_eval(n.value)
                    except (ValueError,TypeError):pass
    get=env['getMovieData'];trace=[]
    def observed(url,*args,**kwargs):
        # No cache/retry delays in the diagnostic itself; APK defaults unchanged.
        kwargs.update(retry=False,cache=0)
        start=time.monotonic();row={'host':urlparse(url).hostname,'path':urlparse(url).path}
        try:
            result=get(url,*args,**kwargs);row.update(ok=True,bytes=len(result.encode()))
            return result
        except env['_SmartedLinkError'] as error:
            row.update(ok=False,kind=error.kind,http_status=error.status)
            # Candidate must never silently turn an unexpected local exception
            # into a remote-server limitation.
            if error.kind=='resolver':raise
            raise
        finally:
            row['seconds']=round(time.monotonic()-start,3);trace.append(row)
    env['getMovieData']=observed
    report={'kind':'candidate-real-metadata-requests-not-physical-playback','apk_sha256':hashlib.sha256(a.apk.read_bytes()).hexdigest(),
            'native_plays':0,'trace':trace,'cases':[],'dialogs':dialogs,'no_dns_proxy_vpn_added':True,'status':'not_tested'}
    try:
        origin='https://'+env['OVERFLIXTV_HOST']+'/'
        page=observed(origin)
        links=list(dict.fromkeys(urljoin(origin,x) for x in re.findall(r'href=["\x27]([^"\x27]+)',page)))
        cases=[('movie',x) for x in links if '/filmes/online/' in x][:2]
        series=next((x for x in links if '/series/online/' in x),None)
        if series:
            page=observed(series)
            cases += [('episode',x) for x in list(dict.fromkeys(urljoin(series,x) for x in re.findall(r'href=["\x27]([^"\x27]+)',page))) if '/episodios/online/' in x][:2]
        for kind,url in cases:
            reference='movie2='+url.rstrip('/').split('/')[-1] if kind=='movie' else 'serie3='+url
            value=env['overflix_resolver'](reference)
            selected=bool(value and value!='stop')
            row={'kind':kind,'selected':selected,'url_syntax_valid':False,'handoff_to_native_player':'NOT executed'}
            if selected:
                row['url_syntax_valid']=env['_smarted_link_url'](value)==value
                row['final_embed_host']=urlparse(value).hostname
            report['cases'].append(row)
        report['status']='metadata_links_selected_not_playback' if len(report['cases'])>=2 and all(r['selected'] for r in report['cases']) else 'live_catalog_or_link_selection_incomplete'
    except env['_SmartedLinkError'] as error:
        report.update(status='remote_request_failed_candidate_not_functionally_validated',failure_kind=error.kind,http_status=error.status,visible_message=env['_smarted_link_failure_message']())
    a.out.parent.mkdir(parents=True,exist_ok=True);a.out.write_text(json.dumps(report,indent=2)+'\n')
    transfer('Brazuca candidate actual requests',report)

if __name__=='__main__':main()
