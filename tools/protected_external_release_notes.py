#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);r=json.loads((folder/'preservation.json').read_text());tag='smarted-external-vigia-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']
s=f'''# SMARTEDTV — somente vigia externo; VAST cd79319 intacto

Candidato de correção externa. Não é uma nova aprovação física/provedor do motor VAST.

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

Referência escolhida pelo usuário: cd79319d50581237db7629160b719a8317c3a9f8, APK SHA-256 d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c.
Commit de geração: {os.environ['GITHUB_SHA']}.
SHA-256 final: {r['apk_sha256']}.
Bytes: {r['apk_bytes']}.

## Única alteração APK

assets/addons/service.smarted.bootstrap/ao_vivo.py.
{r['preserved_entries']} entradas preservadas. Nenhuma alteração em VAST, helpers/regras/URLs/macros/tracking/callbacks internos, Manifest/DEX/player nativo, skin/UI, VIP ou AdMob. Todos os outros payloads são idênticos byte a byte (assinaturas de empacotamento excetuadas). Mesmo certificado da referência, v1/v2/v3, ARM32/ARM64 e alinhamento 16KB verificados. Reempacotado/reassinado, não reconstruído do zero.

## Causa e correção

O vigia de imagem antigo guardava o canal A e observava apenas se qualquer vídeo estava tocando. Em reprodução controlada da fonte exata, podia reabrir A depois de B, durante VOD ou anúncio. Isso comprova o defeito do componente externo, não a causa física única de relatos passados.

Sessão externa com identidade própria e cancelamento permanente; nova sessão invalida a anterior e acorda o worker. Leitura apenas dos indicadores originais de sessão/retorno e _em_vast, mais identidade nativa do stream. Nenhum indicador do motor é escrito. Callback/worker atrasado mantém o token revogado, inclusive A→B→A, e não pode adotar uma geração nova. Chamadas do vigia a PlayMedia têm verificação final e consumo de uma única abertura. Chamadas legadas de ads_vast/ad_return sem token preservam integralmente a retomada original; não são bloqueadas pelo token externo. O finally antigo não apaga a sessão nova. Proxy/TLS/URLs, classificação live/VOD, política existente de Surface, limites e mecanismo de retomada dos anúncios não são substituídos.

O gate impede NOVOS pedidos antigos depois da invalidação. Não se afirma poder retirar uma operação já entregue à fila nativa antes de uma troca do usuário, nem garantir ordenação C++ sem teste físico.

## Testes

27 testes externos passaram ANTES de gerar o APK, localmente e no runner: A→B, VOD, anúncio, retorno normal de nova sessão após anúncio, A→B→A, callbacks atrasados, 20 gerações e 20 workers Python reais, despertar sem join no chamador, Thread.start falhando, marcador já aplicado, stop/sem imagem, abertura única e rechecagem após preparação de proxy. Relógio/player são doubles; threads de concorrência são threads Python reais, não player Android.

14 contratos estáticos verificados por AST, sem executar/importar os módulos congelados. Abertura de VOD/canal pelo provider usa o player/ResolvedUrl nativo: a entrada de anúncios é o observador registrado pelo serviço, não uma chamada direta do provider. Nenhuma ligação foi substituída. npm run verify aprovado (skips históricos explícitos).

Ensaio de instalação/boot Android separado, com limitações em native-boot-summary.json. **Não há novo teste nativo/físico de VOD+anúncio/Live+anúncio, inventário ou contabilização Clickadilla nesta entrega.** Os três live nativos antigos da referência não contam como testes novos. Defeitos/riscos internos do motor foram apenas documentados e não corrigidos.

## Hashes protegidos antes/depois

| Arquivo | SHA-256 antes | SHA-256 depois | Idêntico |
|---|---|---|---|
'''
for name,p in r['protected'].items():s+=f"| {name.rsplit('/',1)[-1]} | {p['before_sha256']} | {p['after_sha256']} | {p['identical']} |\n"
s+='\nDiff completo do aplicativo em ao_vivo.py.diff e prova integral em preservation.json. Referência congelada e relatório de leitura no artefato protected-cd79319-reference-and-external-audit do run. Dropbox oficial intacto, sem merge.\n'
(folder/'INSTALLATION.md').write_text(s)
