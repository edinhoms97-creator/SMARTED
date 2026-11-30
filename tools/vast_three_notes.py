#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);audit=json.loads((folder/'preservation.json').read_text());run=os.environ['GITHUB_RUN_ID'];attempt=os.environ['GITHUB_RUN_ATTEMPT'];source=os.environ['GITHUB_SHA']
tag=f'smarted-original-ads-{run}-{attempt}'
notes=f'''# SMARTED — três ajustes autorizados sobre a versão recuperada

[Baixar APK universal](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

Base EXATA: build 45992589750, fonte 6b45630cf007191c22f8c74305c3321647527949.
SHA-256 da base: `f6ecfb6059bd1afbfadb9bd81065f45887781c1223e2d85b3bf19f748c7f44c6`.
Cópia intocada `reference-original.apk` preservada no artefato CI.

Somente três ajustes:
1. Remoção do cooldown de 120 segundos, com uma tentativa por novo conteúdo identificado. Pause/seek/reconexão do mesmo conteúdo não criam novas tentativas; sem repetição periódica. No-fill/falha libera conteúdo sem nova tentativa nessa abertura. VIP preservado.
2. O monitor original já observa filmes, episódios e TV. Novo canal fica elegível na mesma rota VAST, inclusive se Kodi mantiver o número de sessão. Nenhum novo player, gancho, watchdog ou serviço.
3. Tracking dos URLs fornecidos no Wrapper/InLine efetivamente percorrido, com Impression após a confirmação original de início, dedup por evento/URL/reprodução, start/quartis observados/complete/skip/error, creativeView e progress com offset. Não inventa quartis não observados ao finalizar. Mesma mídia em nova abertura pode registrar nova impressão legítima. Macros e transporte preexistentes preservados, contexto adicional aplicado somente a pixels.

VAST/tag original `https://vast.yomeno.xyz/vast?spot_id=1508180` INALTERADO. Tag transport, seleção Wrapper/InLine/VMAP, macros existentes, watchdogs, sleeps, player e restauração preservados por comparação AST/byte. Sem patches de versões posteriores e sem alterações Brazuca/DNS. AdMob, VIP, skin, Manifest, DEX, libs e todos os demais arquivos idênticos.

Apenas `assets/addons/service.smarted.bootstrap/ads_regra.py`, `smart_ads.py` e `ads_vast.py` diferem (além de assinatura). {audit['preserved_entries']} entradas preservadas. Inventário individual em all-entries.json.

Reempacotado, realinhado 16 KB e reassinado com o MESMO certificado da referência, verificado com apksigner; ARM32 e ARM64 preservados. Sem recompilar Kodi/DEX/recursos. Manifest/versionCode preservados.

**Limites:** testes automatizados dos módulos originais e pixels em servidor HTTP local não comprovam filmes/séries/canais no aparelho nem contabilização no painel Clickadilla. Não foram fabricadas impressões de produção nem novos no-fills. Teste físico e painel ainda precisam de validação. Não desinstale nem apague seus dados se houver conflito de instalação.

Fonte do APK: `{source}`.
SHA-256: `{audit['apk_sha256']}`.
Tamanho: {audit['apk_bytes']} bytes.
'''
(folder/'INSTALLATION.md').write_text(notes)
