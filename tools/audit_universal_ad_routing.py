#!/usr/bin/env python3
"""Read-only audit of the recovered 1.0.161 binary. Never imports app code.

This is NOT an implementation, an ad request, a device test or a license test.
Stop at a frozen-routing conflict rather than silently changing ads/globals.
"""
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

APK_SHA = '1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414'
PREFIX = 'assets/addons/service.smarted.bootstrap/'


def sha(data):return hashlib.sha256(data).hexdigest()


def function(tree, name):
    return next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name)


def routing_contract(source, admob):
    smart = ast.parse(source)
    router = function(smart, 'motor_anuncio')
    body = list(router.body)
    if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):
        body=body[1:]
    unconditional = len(body)==1 and isinstance(body[0],ast.Return)
    value = body[0].value if unconditional else None
    fixed_vast = bool(isinstance(value,ast.Tuple) and value.elts and isinstance(value.elts[0],ast.Name) and value.elts[0].id=='MOTOR_VAST')
    constants = {}
    for n in ast.parse(admob).body:
        if isinstance(n,ast.Assign) and isinstance(n.value,ast.Constant):
            for target in n.targets:
                if isinstance(target,ast.Name) and target.id=='ENABLED':constants[target.id]=n.value.value
    vip_guards={}
    for name in ('mostrar_preroll','mostrar_abertura'):
        n=function(smart,name)
        vip_guards[name]={'line':n.lineno,'calls_vip_ativo':any(isinstance(x,ast.Call) and isinstance(x.func,ast.Name) and x.func.id=='vip_ativo' for x in ast.walk(n))}
    return dict(router_function='smart_ads.motor_anuncio',router_line=router.lineno,
                router_source=ast.get_source_segment(source,router),unconditional_vast=fixed_vast,
                admob_config_enabled=constants.get('ENABLED'),vip_guards=vip_guards,
                vip_check_source=ast.get_source_segment(source,function(smart,'vip_ativo')),
                detector_present=any(isinstance(n,ast.FunctionDef) and n.name=='perfil_dispositivo' for n in smart.body),
                status='blocked-frozen-routing' if fixed_vast else 'requires-manual-analysis',
                changes_required_to_frozen_routing=fixed_vast,
                note='Adding an external detector/SDK cannot change an unconditional protected return. No monkeypatch or false VIP flag is permitted.')


def audit(apk, out):
    apk,out=Path(apk),Path(out)
    before=sha(apk.read_bytes())
    if before!=APK_SHA:raise ValueError('Wrong APK; use only recovered build 46691361022')
    out.mkdir(parents=True,exist_ok=True)
    backup=out/'backup/SMARTEDTV-1.0.161-original.apk';backup.parent.mkdir(exist_ok=True)
    shutil.copyfile(apk,backup)
    assert sha(backup.read_bytes())==before
    protected={};inventory={}
    with zipfile.ZipFile(apk) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError('Duplicate ZIP paths')
        for n in z.namelist():
            if n.endswith('/'):continue
            data=z.read(n);inventory[n]={'bytes':len(data),'sha256':sha(data)}
            if n.startswith(PREFIX) or ('smarted' in n.lower() and n.endswith('.py') and any(w in Path(n).name.lower() for w in ('vast','ads_','ad_return','tracking'))):
                protected[n]={'before_sha256':sha(data),'after_sha256':sha(data),'identical':True}
        source=z.read(PREFIX+'smart_ads.py').decode('utf-8-sig')
        contract=routing_contract(source,z.read(PREFIX+'ads_admob.py').decode('utf-8-sig'))
        extra={}
        for name,selected in [('vip.py',('ativa',)),('variante.py',('classificar_dispositivo','e_tv','compatibilidade_admob'))]:
            data=z.read(PREFIX+name);text=data.decode('utf-8-sig');tree=ast.parse(text)
            from inspect_ad_contract import Redact
            import copy
            extra[name]={'sha256':sha(data),'functions':[n.name for n in tree.body if isinstance(n,ast.FunctionDef)],
                         'selected_read_only_contract':{n.name:ast.unparse(Redact().visit(copy.deepcopy(n))) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in selected}}
        dex_markers={}
        markers=('Lcom/google/android/gms/ads/MobileAds;','Lcom/google/android/gms/ads/AdRequest;',
                 'Lcom/google/android/gms/ads/interstitial/InterstitialAd;','Lsmartedtv/full/PreRollActivity;',
                 'Lsmartedtv/full/AppOpenActivity;')
        for n in z.namelist():
            if n.endswith('.dex') and '/' not in n:
                data=z.read(n)
                dex_markers[n]={m:m.encode() in data for m in markers}
    after=sha(apk.read_bytes());assert after==before
    report=dict(status=contract['status'],base=dict(apk_sha256=before,apk_bytes=apk.stat().st_size,build=46691361022,commit='d2e11f12d2d15c5b1e8748146c0973813de345a7'),
                apk_sha256_after_audit=after,backup_verified=True,protected=protected,routing=contract,access_and_detection=extra,
                dex_string_markers=dex_markers,dex_marker_limits='Presence is not SDK initialization, successful loading or ad playback proof.',
                application_files_modified=[],application_code_executed=False,new_apk_generated=False,
                ads_requested=0,license_state_modified=False,license_runtime_validation='not-executed',
                mobile_native_tests='not-executed',tv_native_tests='not-executed',
                alternative='A separate device/AdMob module plus explicit permission for the smallest dispatch connection; no fully external exclusive split is proven possible under frozen integration.')
    (out/'all-entries.json').write_text(json.dumps(inventory,indent=2)+'\n')
    (out/'audit.json').write_text(json.dumps(report,indent=2)+'\n')
    payload=base64.b64encode(gzip.compress(json.dumps(report).encode())).decode()
    for i in range(0,len(payload),3500):
        print('::notice title=Universal routing read-only audit::'+json.dumps({'part':i//3500,'total':(len(payload)+3499)//3500,'data':payload[i:i+3500]}))
    return report


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('apk');p.add_argument('out');a=p.parse_args();audit(a.apk,a.out)
