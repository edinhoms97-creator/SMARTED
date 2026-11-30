#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);audit=json.loads((folder/'preservation.json').read_text());run=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];commit=os.environ['GITHUB_SHA'];tag=f'smarted-original-ads-{run}-{attempt}'
text=f'''# VAST TV ao vivo — correção exclusiva do vigia do canal

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

Base exclusiva: APK 46466727859, SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`, confirmado pelo usuário como perfeito em filmes/séries. Cópia original intocada preservada no artefato CI.

**Única função alterada:** `vigiar` em `assets/addons/service.smarted.bootstrap/ao_vivo.py`.
O vigia de imagem do canal podia vencer seu prazo durante o VAST e reabrir o canal, interrompendo o anúncio. Agora o vigia antigo abandona a checagem durante o ciclo VAST e sua recuperação é serializada com o lock já existente do monitor, sem espera. Isso fecha a corrida no instante da reabertura. Ao terminar o ciclo, o código original continua retomando o canal e iniciando nova checagem. Não foram alterados duração/timeout, critérios de conclusão, callbacks VAST ou recuperação por erro.

`ads_vast.py`, `smart_ads.py`, `ads_regra.py`, tracking Clickadilla, VOD, URLs, Wrapper/InLine, macros, frequência, AdMob, player nativo, UI, Manifest e todo o restante permanecem BYTE A BYTE iguais. {audit['preserved_entries']} entradas preservadas; inventário individual em all-entries.json. Nenhuma correção Brazuca ou mudança de player/retomada VOD importada.

**Testes:** reprodução controlada do defeito na base e ausência da interrupção após a mudança; Ended/complete antes da retomada do canal; regressão pareada de VOD para conclusão/erro/timeout/não-início; lock concorrente/último instante, liberação em exceções e recuperação original do canal depois do anúncio. Esses testes usam os módulos exatos com player/clock/callbacks controlados; NÃO são comprovação de anúncio real chegando ao final em TV física. Tracking de produção não foi enviado para simular aprovação.

Reempacotado, alinhado 16 KB e reassinado com o MESMO certificado da base. Universal ARM32/ARM64, Manifest/versionCode preservados. Sem recompilar Kodi/DEX/recursos. Não desinstale nem limpe dados se houver conflito de instalação.

Commit do APK: `{commit}`.
SHA-256: `{audit['apk_sha256']}`.
Tamanho: {audit['apk_bytes']} bytes.
'''
(folder/'INSTALLATION.md').write_text(text)
