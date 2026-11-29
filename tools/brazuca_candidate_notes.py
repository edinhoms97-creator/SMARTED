#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);audit=json.loads((folder/'preservation.json').read_text());live=json.loads((folder/'live-requests.json').read_text())
run=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];source=os.environ['GITHUB_SHA'];tag='smarted-content-'+run+'-'+attempt
text='''# APK candidato — correção local do resolvedor Brazuca

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/'''+tag+'''/SMARTEDTV-universal.apk)

**Não é uma versão funcionalmente validada em aparelho.** Corrige defeitos locais; não torna disponível um servidor remoto que não responde.

Base exclusiva: APK original restaurado do build 45996397116, fonte 9436b5ef63fe1e4d569328990c92ab1514ce9b0b, SHA-256 `33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67`. Cópia intocada `reference-original.apk` preservada no artefato CI.

Mudanças exclusivamente em duas entradas:
- `assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`;
- `assets/smarted/profile/addons/packages/plugin.video.BrazucaPlay.Matrix-2.1.4.zip`, somente `plugin.video.BrazucaPlay.Matrix/default.py` dentro dele.

As alterações tratam erros de obtenção de links: DNS/TCP/TLS/timeout/HTTP/resposta vazia, removem a repetição insegura com verify=False, validam URL HTTP(S), resolvem redirecionamento JSON relativo e substituem apenas os literais enganosos dos avisos. Não mudam endpoints, cabeçalhos, timeouts ou a política de tentativas original. Sem novo DNS alternativo, proxy ou VPN. O transporte/resolução de DNS preexistente do addon não foi substituído.

VAST `https://vast.yomeno.xyz/vast?spot_id=1508180`, AdMob, DEX, bibliotecas ARM32/ARM64, identidade, Manifest, player nativo, skin, telas, configurações e bootstrap permanecem byte a byte iguais. '''+str(audit['preserved_entries'])+''' entradas preservadas; inventário individual em all-entries.json. Nenhum patch VAST posterior importado.

Reempacotado, realinhado 16 KB e reassinado usando o MESMO certificado de teste da base; verificado com apksigner e comparação dos certificados. Manifest/versionCode intocados. Não é uma compilação do Kodi ou DEX.

**Limite de entrega ao perfil:** somente os resolvedores EMBUTIDOS são alterados. Sem editar bootstrap, não se promete migração automática de um addon já existente no armazenamento do Kodi. Não desinstale nem apague seus dados para tentar aplicar o candidato. A presença do novo resolvedor no perfil e o comportamento em dispositivo ainda precisam de validação. Não instalar um pacote antigo de addon sobre um perfil diferente como atalho.

**Rede real nesta execução:** `'''+live['status']+'''`. Veja live-requests.json. Testes locais de sucesso/falhas usam doubles e HTTP local; não são prova de acesso à fonte ou reprodução Kodi. Nenhum teste físico em Wi-Fi, rede móvel ou TV Box executado. Nenhuma consulta de anúncio para obter fill.

Fonte desta entrega: `'''+source+'''`.
SHA-256 APK: `'''+audit['apk_sha256']+'''`.
Tamanho: '''+str(audit['apk_bytes'])+''' bytes.

Original do Dropbox não sobrescrito; sem merge.
'''
(folder/'CANDIDATE.md').write_text(text)
