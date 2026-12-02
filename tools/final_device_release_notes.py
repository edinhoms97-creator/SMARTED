#!/usr/bin/env python3
"""Emit exact final APK delivery identity and limits after all required gates."""
import json,os,re
from pathlib import Path
w=Path('.cache/device-final');out=w/'release';r=json.loads((out/'preservation.json').read_text());n=json.loads((out/'native-preservation.json').read_text())
badging=(out/'badging.txt').read_text();pkg=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging)
assert pkg and pkg[1]=='smartedtv.full' and 'armeabi-v7a' in badging and 'arm64-v8a' in badging
assert 'ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84' in (out/'signature.txt').read_text()
assert 'Ran 8 tests' in (out/'controlled-tests.txt').read_text() and 'skipped' not in (out/'controlled-tests.txt').read_text()
assert 'Ran 16 tests' in (out/'vast-regressions.txt').read_text()
assert 'PASS 17 controlled native policy cases' in (out/'native-policy-tests.txt').read_text()
commit=os.environ['GITHUB_SHA'];run=os.environ['GITHUB_RUN_ID'];tag=os.environ['TAG']
text=f'''# SMARTEDTV — final: anúncios exclusivos por dispositivo e engrenagem VAST

## Download e identidade

- [SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit utilizado: `{commit}`
- Pacote: `{pkg[1]}`; versão interna `{pkg[3]}` / código `{pkg[2]}` preservados.
- ARMv7 e ARM64 preservados; mesmo certificado, assinatura v1/v2/v3 e alinhamento verificados.
- Base de produção confirmada pelo usuário: SHA `{r['base_sha256']}`, release `smarted-home-brazuca-46789951795-1`.
- Build/testes: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}

## Alterações estritamente solicitadas

**Engrenagem:** os diálogos Busy das três skins mantêm exatamente a apresentação normal, exceto por uma condição de visibilidade/alpha instantâneo durante a sessão VAST. A propriedade é aplicada no escopo do observer existente compartilhado por VOD e Live e removida em `finally`, inclusive em erro. O carregamento do conteúdo volta às regras originais; nenhum spinner é forçado. Fecham-se somente os diálogos de carregamento, sem novos controles/player. Callbacks, tracking, macros, duração e códigos de conclusão do observer permanecem intactos.

**Mobile:** somente AdMob, sem fallback para VAST. A decisão é compartilhada entre interpretadores por janela Kodi e lock de arquivo existentes, permanecendo fixa até reiniciar o app para não alternar redes por sinais transitórios. Reutiliza o classificador Android/Kodi e a ponte já existentes: App Open para abertura, Interstitial para vídeo de canal. IDs de produção já existentes e conferidos:

- Aplicativo: `ca-app-pub-2066014755407744~5076693043`
- Abertura: `ca-app-pub-2066014755407744/4214378379`
- Vídeo de canal: `ca-app-pub-2066014755407744/3572039686`

**TV/Box/Stick:** somente VAST ClickAdilla `https://vast.yomeno.xyz/vast?spot_id=1508180`. Classificação por sinais Android/Kodi, features Leanback/television/Fire TV, características de ROM, nomes e hardware já conhecidos; não somente touchscreen. O SDK AdMob começa sem autorização; o MobileAdsInitProvider permanece desativado em todos os dispositivos. Inicialização e ambos os pontos de load têm guardas nativas. A atividade original autoriza exclusivamente mobile e rejeita sinais de TV também na camada Android. Não há migração automática de mobile para VAST por falta de inventário/erro SDK.

## Arquivos efetivamente alterados no APK

'''+''.join('- `'+p+'`'+(' (novo)' if p in r['added'] else '')+'\n' for p in r['changed'])+f'''
No DEX da ponte foram alteradas apenas `SmartAds.init`, `AdTela.onCreate`, `AppOpenActivity.carregar` e `PreRollActivity.carregar`, adicionando `DeviceAdGate`. A comparação do DEX assinado/decodificado exige o patch pretendido e preserva semanticamente as demais {n['unrelated_classes_semantically_preserved']} classes e todos os demais métodos dessas quatro classes. Os outros DEX/SDKs, bibliotecas do player e recursos Android não foram reconstruídos.

## Preservação verificada

- Perfil e manifesto nativo: **2.136 arquivos e zero divergências de hash**; correção de instalação preservada.
- Providers Brazuca e dados da migração/updater, nove hooks existentes, bootstrap, categorias, Favoritos e integração do catálogo mantidos byte a byte em relação à base funcional.
- Motor `ads_vast.py`, sender/macros/tracking, regras, retorno e player nativo preservados. `vast_live.py` recebe apenas o escopo visual e a manutenção dos diálogos Busy durante a espera original; testes AST removem exclusivamente essas adições e exigem igualdade integral com a função original.
- VIP/códigos, checkout, QR, Home, navegação, imagens, banners e fontes não modificados. Nas skins, somente `DialogBusy.xml` tem a condição visual pedida; nenhum redesenho ou alteração de navegação.
- Não há mudança dos seeds hash-pinned nem de endpoints ClickAdilla/Brazuca. Migrações continuam limitadas às revisões conhecidas como na versão funcional.

## Verificações efetivamente executadas

- **8 testes controlados/estáticos**, incluindo dispatch exclusivo sem fallback, VOD e Live com supressão Busy, liberação antes do conteúdo/erro, proteção de owner contra cleanup atrasado, ausência de chamadas player/tracking no helper e contratos nos bytes exatos do APK-base.
- **17 casos JVM controlados** de política Android: celulares/tablets, TV com touchscreen, box declarado tablet, Fire TV/Stick, Amlogic, X96, projetor e inicialização sem autorização. Não são aparelhos físicos nem execução do SDK.
- **16 regressões controladas VAST** originais; não enviam pixels de produção.
- **5 testes do contrato de instalação**, mais auditoria integral do perfil e dos arquivos do APK final.
- DEX assinado decodificado novamente: guards antes de init/load, APIs de formato App Open/Interstitial e IDs, igualdade de todas as demais classes/métodos, provider de inicialização automática desativado no manifesto binário.
- Assinatura/certificado, alinhamento, pacote/versão, arquiteturas, invariantes de catálogo/VIP/checkout e SHA final conferidos.

## Limites honestos

Não foram executados testes físicos nem solicitados anúncios de produção por estas verificações. A aparência efetiva da engrenagem em pixels durante VOD/Live, a inicialização/exibição real AdMob e ausência de tráfego AdMob em cada modelo de TV dependem da validação no dispositivo. As evidências acima são controladas/estáticas, não aprovação física ou de inventário. O catálogo funcional foi confirmado pelo usuário na base e preservado por comparação de bytes; não foi reconsultado nem revalidado integralmente nesta entrega. Nenhum novo teste de add/remove de Favoritos foi declarado aprovado.

Instale como atualização preservando os dados; não desinstale nem limpe o perfil. Nenhuma release anterior é sobrescrita. Esta é uma nova release final autorizada; os limites de validação continuam explícitos.
'''
(out/'INSTALLATION.md').write_text(text)
for file in w.glob('*.diff'):(out/file.name).write_bytes(file.read_bytes())
(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
print('::notice title=Final universal APK identity::'+json.dumps({'sha256':r['apk_sha256'],'commit':commit,'version':pkg[3],'version_code':pkg[2],'changed':r['changed'],'physical_tests':False}))
