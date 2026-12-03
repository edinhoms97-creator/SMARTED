#!/usr/bin/env python3
"""Read pinned original APK; inspect callbacks and run XML parser ONLY.

Never launches Kodi, plays media, invokes complete, sends pixels or changes APK.
The fixture XML is obtained from the existing lab script, not a new VAST setup.
"""
import ast,base64,gzip,hashlib,json,re,sys,types,zipfile
from pathlib import Path

BASE_SHA='93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c'
PREFIX='assets/addons/service.smarted.bootstrap/'
PARSER_NAMES={'_texto','_urls_de_evento','_urls_de_impressao','_media_escolhido','_inteiro',
              '_segundos','_duracao','_duracao_texto','sem_namespace','escolher_anuncio','_vast_tracking_metadata'}
AUDIT_NAMES=PARSER_NAMES|{'reproduzir','exibir_e_devolver','exibir','_vast_tracking_send',
                         '_aguardar_anuncio_tocar','_player_tocando_video','_arquivo_atual'}


def audit(apk,lab_script):
    apk=Path(apk)
    with apk.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
    if sha!=BASE_SHA:raise ValueError('Only original approved baseline accepted')
    result={'apk_sha256':sha,'read_only':True,'playback_test':False,'pixels_sent':False,'modules':{}}
    with zipfile.ZipFile(apk) as z:
        for name in ('ads_vast.py','smart_ads.py'):
            raw=z.read(PREFIX+name);source=raw.decode('utf-8-sig');tree=ast.parse(source)
            selected={}
            for node in tree.body:
                if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in (AUDIT_NAMES if name=='ads_vast.py' else {'MonitorPreRoll','tocar_anuncio_de_video'}):
                    selected[node.name]={'line':node.lineno,'end_line':node.end_lineno,'source':ast.get_source_segment(source,node)}
            result['modules'][name]={'sha256':hashlib.sha256(raw).hexdigest(),'selected':selected}
            if name=='ads_vast.py':vast_tree=tree
    # Extract the original lab's existing fixture-producing function in isolation.
    # Calling only its exact fixture branch cannot contact any network endpoint.
    script=Path(lab_script).read_bytes();lab=ast.parse(script)
    fetch=next(n for n in ast.walk(lab) if isinstance(n,ast.FunctionDef) and n.name=='fetch')
    namespace={'vast':types.SimpleNamespace(VAST_TAG_PADRAO='offline-fixture-selector'),
               'context':{'cycle':'complete-contract'},'emit':lambda *a,**kw:None}
    exec(compile(ast.Module(body=[fetch],type_ignores=[]),'<existing-lab-fixture>','exec'),namespace)
    xml=namespace['fetch']('offline-fixture-selector')
    definitions=[n for n in vast_tree.body if isinstance(n,ast.FunctionDef) and n.name in PARSER_NAMES]
    quartis=next(n for n in vast_tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='QUARTIS' for t in n.targets))
    env={'re':re}
    exec(compile(ast.Module(body=[quartis,*definitions],type_ignores=[]),'<original-APK-parser>','exec'),env)
    selected=env['escolher_anuncio'](xml,180)
    if not selected:raise ValueError('Original parser did not select lab creative')
    ad=env['_vast_tracking_metadata'](selected,[('http://10.0.2.2:18765/fixture.vast',xml)])
    expected='http://10.0.2.2:18765/pixel/complete?cycle=complete-contract'
    result['offline_parser_check']={'label':'Parser contract only, NOT playback or completion evidence',
        'lab_script_sha256':hashlib.sha256(script).hexdigest(),'fixture_xml_sha256':hashlib.sha256(xml).hexdigest(),
        'selected_media':ad['url'],'duration':ad['duracao'],
        'complete_urls':ad['eventos'].get('complete',[]),
        'complete_mapped_to_selected_creative':expected in ad['eventos'].get('complete',[]),
        'tracking_dedupe_initially_empty':len(ad['_vast_sent'])==0}
    if not result['offline_parser_check']['complete_mapped_to_selected_creative']:raise ValueError('Complete mapping failed')
    return result

if __name__=='__main__':
    result=audit(sys.argv[1],sys.argv[2]);payload=base64.b64encode(gzip.compress(json.dumps(result).encode())).decode()
    if len(payload)>32000:raise ValueError('Contract exceeds annotation budget')
    for i in range(0,len(payload),3200):print('::notice title=Original complete contract::'+json.dumps({'part':i//3200,'total':(len(payload)+3199)//3200,'data':payload[i:i+3200]}))
