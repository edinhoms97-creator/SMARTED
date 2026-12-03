#!/usr/bin/env python3
"""Read-only audit of the user's explicitly requested original CI artifact.

No rebuilding, ZIP writes, resigning, VAST calls or substitution of newer APKs.
"""
import ast,hashlib,json,sys,zipfile
from pathlib import Path
RUN='45996397116'
SOURCE='9436b5ef63fe1e4d569328990c92ab1514ce9b0b'
TAG='https://vast.yomeno.xyz/vast?spot_id=1508180'
PREFIX='assets/addons/service.smarted.bootstrap/'
ALLOWED={PREFIX+n for n in ('smart_ads.py','ads_vast.py','ads_regra.py','ads_admob.py')}

def constant(source,name):
    values=[ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)]
    if len(values)!=1:raise ValueError('Unexpected constant '+name)
    return values[0]

def main(folder):
    apk=folder/'SMARTEDTV-universal.apk'
    digest=hashlib.sha256(apk.read_bytes()).hexdigest()
    manifest=(folder/'SMARTEDTV-universal.apk.sha256').read_text().split()
    assert manifest==[digest,'SMARTEDTV-universal.apk'],'Original checksum mismatch'
    installation=(folder/'INSTALLATION.txt').read_text()
    assert SOURCE in installation,'Wrong original artifact source'
    preservation=json.loads((folder/'preservation.json').read_text())
    assert set(preservation['changed'])==ALLOWED,'Not the four-file cycle'
    assert preservation['preserved_entries']==8048,'Unexpected historical inventory'
    with zipfile.ZipFile(apk) as z:
        vast=z.read(PREFIX+'ads_vast.py').decode()
        rules=z.read(PREFIX+'ads_regra.py').decode()
        smart=z.read(PREFIX+'smart_ads.py').decode()
        admob=z.read(PREFIX+'ads_admob.py').decode()
        assert constant(vast,'VAST_TAG_PADRAO')==TAG,'Wrong VAST tag'
        assert constant(rules,'INTERVALO')==0,'Cooldown was not removed'
        assert constant(admob,'ENABLED') is False,'Unexpected AdMob activation'
        motor=next(n for n in ast.parse(smart).body if isinstance(n,ast.FunctionDef) and n.name=='motor_anuncio')
        assert len(motor.body)==1 and isinstance(motor.body[0],ast.Return)
        assert isinstance(motor.body[0].value,ast.Tuple) and isinstance(motor.body[0].value.elts[0],ast.Name)
        assert motor.body[0].value.elts[0].id=='MOTOR_VAST','VAST is not selected'
        assert {'lib/armeabi-v7a/libkodi.so','lib/arm64-v8a/libkodi.so'}.issubset(z.namelist()),'Not the universal APK'
    assert hashlib.sha256(apk.read_bytes()).hexdigest()==digest,'APK changed during audit'
    report=dict(original_run=int(RUN),original_source=SOURCE,apk_sha256=digest,apk_bytes=apk.stat().st_size,
        restored_original_artifact_without_rebuild_or_resign=True,vast_selected=True,vast_tag=TAG,
        interval_seconds=0,admob_enabled=False,original_preservation=preservation,
        no_new_provider_or_native_playback_test=True)
    (folder/'restored-cycle-audit.json').write_text(json.dumps(report,indent=2)+'\n')
    notes='''# Ciclo original restaurado — 45996397116

APK original do artefato CI preservado, sem recompilar, reempacotar ou reassinar.
Fonte: '''+SOURCE+'''.

VAST Clickadilla #1508180 selecionado; AdMob desativado; INTERVALO=0.
Uma tentativa por abertura real de canal/filme/episódio. Pause, seek, reconexão e retorno do anúncio não criam nova tentativa. No-fill/falha libera o conteúdo; VIP continua isento.

Auditoria histórica: quatro arquivos de anúncios alterados; 8.048 entradas preservadas, incluindo skin e inicialização originais daquele ciclo.

Esta é uma volta ao ciclo solicitado, SEM as mudanças posteriores de VAST, tracking, entrada ou recuperação de DNS. Não há promessa de fill atual da tag antiga ou de reprodução física a partir desta restauração. Assinatura original de teste mantida; faça backup antes de remover qualquer instalação se houver conflito de assinatura.

SHA-256: `'''+digest+'''`
Tamanho: '''+str(apk.stat().st_size)+''' bytes.

[Baixar APK](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-original-ads-45996397116-1/SMARTEDTV-universal.apk)
[Build original](https://github.com/edinhoms97-creator/SMARTED/actions/runs/45996397116)
'''
    (folder/'RESTORED-CYCLE.md').write_text(notes)
    print('::notice title=Original cycle restored audit::'+json.dumps(report))

if __name__=='__main__':main(Path(sys.argv[1]))
