#!/usr/bin/env python3
"""Publish validation evidence only after all signed-byte and test gates pass."""
import json,os
from pathlib import Path
w=Path('.cache/vast-all-android');out=w/'release'
p=json.loads((out/'preservation.json').read_text());n=json.loads((out/'native-preservation.json').read_text());cases=json.loads((out/'category-device-cases.json').read_text());terminal=json.loads((out/'terminal-cases.json').read_text());providers=json.loads((out/'provider-hook-preservation.json').read_text())
counts={'policy-session-tests.txt':15,'vip-tests.txt':9,'engine-ui-tests.txt':4,'preserved-admob-return-tests.txt':18}
for name,count in counts.items():
 text=(out/name).read_text();assert 'Ran %d tests'%count in text and '\nOK' in text and 'skipped' not in text,name
assert 'AssertionError: False is not true' in (out/'baseline-regression.txt').read_text()
assert len(cases)==42 and len({(r['device'],r['category']) for r in cases})==42
for r in cases:
 assert r['vast_request_calls_mock']==1 and r['ad_native_started_mock'] and r['content_return_mock'] and r['duplicate_requests_mock']==0 and r['http_status_real'] is None and r['impressions_confirmed_provider'] is None
assert len(terminal)==7 and not any(r['complete_tracking_emitted_mock'] for r in terminal)
assert providers and n['signed_roundtrip_matches_intended'] and n['allowed_returns_false_before_original_code'] and n['authorize_returns_false_before_original_code'] and n['late_show_callbacks_guarded']
assert not p['added'] and not p['removed']
tag=os.environ['TAG'];commit=os.environ['GITHUB_SHA'];run=os.environ['GITHUB_RUN_ID'];url=f'https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/'
text=f'''# SMARTEDTV — validação VAST em todos os Androids + correção de identidade

## Download / identidade
- [APK universal direto]({url}SMARTEDTV-universal.apk)
- SHA-256: `{p['apk_sha256']}`
- Commit: `{commit}`
- CI: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Entrada exata: `{p['base_tag']}`, SHA `{p['base_sha256']}` (versão B investigada).
- Edição publicada como **prerelease de validação**, sem substituir releases anteriores ou enviar ao Dropbox.

## Correção da regressão
A reprodução red/green foi feita no APK B e no candidato assinado: episódio ativo e já anunciado → novo Filme registra seu token → callback atrasado do episódio → handoff do Filme. A base B falha na preservação do token; o candidato mantém a identidade, solicita a oportunidade do Filme e entrega o item ao player simulado.

**Callbacks não criam nem substituem seleções.** Somente o `begin` do resolver explícito atribui a identidade; o handoff vincula o ListItem nativo ao token enquanto ele continua atual, sem consulta de dispositivo sob o lock. O callback de episódio é agora observacional: item antigo ou sem vínculo não pode promover outra oportunidade nem interromper o conteúdo. O antigo worker especulativo `_run` permanece no arquivo para limitar o diff, mas não é chamado por essa entrada. O callback não depende de espera artificial nem escreve CURRENT.

Seleções legítimas continuam usando o mesmo `_attempt`, serialização, motor e handoff. Os {len(providers)} provedores conhecidos do pacote de migração foram inspecionados: cada variante mantém os seis handoffs de `player_normal` e os três de `playlist`, sem alteração dos provedores. A recuperação especulativa de reprodução sem identidade foi desativada: callbacks órfãos são ignorados, não viram seleções. Uma versão externa/desconhecida do provedor que não passa pelo gate não recebe oportunidade inventada pelo monitor; seu conteúdo continua sem bloqueio. Essa limitação é explícita, não uma promessa de suporte a resolvers não identificados.

## Política temporária de provedor
Android TV, TV Box, TV Stick, projetor Android, celular e tablet usam exclusivamente o VAST existente da ClickAdilla. A decisão ignora a seleção AdMob que poderia estar em cache. **A classificação de hardware não foi modificada**; a sobreposição é somente a política desta edição.

AdMob fica preservado e fechado em três camadas:
1. `motor_anuncio` retorna VAST sem fallback; a abertura na Home conserva a política VAST existente de não abrir vídeo escondido sobre a Home.
2. `ads_admob.ENABLED=False`, IDs e código de configuração preservados.
3. Gate nativo `allowed`/`authorize` retorna falso antes do código anterior, bloqueando autorização, SDK init e entradas de carga existentes. Os dois callbacks nativos `onAdLoaded` também consultam esse gate antes de qualquer `show`. Nenhuma biblioteca, ID ou corpo original AdMob foi removido; somente guardas reversíveis foram inseridos. O provider automático do SDK continua desabilitado no manifesto, sem alteração do manifesto.

VIP mantém sua checagem original antes de qualquer anúncio e durante a espera; não há licença ou protocolo novo.

## Preservação do APK
Somente estes arquivos do payload diferem da versão B:
'''+''.join('- `'+name+'`\n' for name in p['changed'])+f'''
**{p['preserved_entries']} entradas inalteradas, zero adicionadas ou removidas.** O DEX alterado é somente o da ponte existente. Seu roundtrip após assinatura corresponde ao código pretendido; somente três classes recebem guardas de política/retorno ({n['unchanged_classes']} outras classes do mesmo DEX intactas). Demais DEX/SDKs são byte a byte iguais.

A tag permanece `https://vast.yomeno.xyz/vast?spot_id=1508180`. Motor VAST, InLine/Wrapper, macros/cachebusters, tracking e deduplicação, Complete nativo, timeouts/watchdogs, Kodi player, controle visual do anúncio e `vast_ui`/XML de spinner são exatamente os da base. A supressão de Busy é liberada antes do callback do conteúdo, verificada pelos testes existentes de UI. Não houve alteração de frequência/cookies/identificadores/configuração de campanha nem geração de impressões de produção nos testes.

VIP/licença única, checkout/QR, desbloqueio/Home, perfis/sementes, Brazuca/migração/atualizações, todos os demais addons, categorias, navegação, favoritos, Live e recursos/bibliotecas/manifesto permanecem iguais fora das alterações de política e identidade expressamente listadas.

## Atualização sem apagar dados
O CI comparou pacote, certificado, versionName/versionCode, minSdk/targetSdk e ABIs ARMv7/ARM64 com a versão B; assinatura v1/v2/v3 e zipalign foram aprovados. Assim, **os pré-requisitos técnicos de atualização sobre a versão B foram preservados** (mesmo pacote `smartedtv.full`, signer e versionCode, sem downgrade). Instalar por cima, sem desinstalar ou limpar dados. **Não houve instalação física para confirmar o comportamento do Package Manager de cada aparelho.** Não há bypass de assinatura e versões antigas assinadas por outro certificado continuam incompatíveis.

## Testes aprovados — controlados, não impressões reais
**46 testes automatizados:** 15 de política/sessão, 9 VIP, 4 de motor/UI e 18 de preservação do retorno AdMob inativo (para futura reativação). Há ainda a auditoria nativa do DEX assinado e a inspeção dos handoffs dos provedores protegidos.

- Matriz de **42 casos**: 7 categorias × 6 perfis Android, cada qual com uma chamada falsa de tag, InLine fixture, callback de início/término nativo simulado, tracking sintético, conteúdo correto e sem segunda solicitação no retorno.
- As mesmas 42 combinações sob VIP: nenhuma solicitação ou tracking.
- Série → Filme; Anime → Filme; Filme → episódio; Live → VOD; Live → Live; mesmo episódio → seleção nova do mesmo episódio.
- Callback atrasado após novo `begin`, novo `begin` durante callback, callback sem identidade, retorno automático plugin, troca manual legítima e 35 seleções seguidas.
- No-fill, falha de solicitação, player recusado, sem início, erro de player, timeout e skip: conteúdo liberado, sem Complete falso e sem AdMob de fallback.
- Ativação VIP durante requisição: nenhum anúncio iniciado; conteúdo liberado.
- Abertura da Home sem AdMob e pré-roll direto sem intento Android AdMob.
- SDK auto-init desativado; entrada nativa de init/load bloqueada; callbacks de show fechados; IDs e implementação retidos, comprovados no DEX assinado.

## Diagnóstico separado / pendências
`category-device-cases.json` e `terminal-cases.json` distinguem categoria/dispositivo, chamadas falsas, resposta fixture/no-fill, início/tracking/Complete sintéticos e falhas. **HTTP/latência reais, impressões confirmadas e Complete recebido pelo fornecedor estão `null`, não zero nem sucesso inventado.** A matriz modela a política de seis tipos de aparelho; não representa seis dispositivos físicos executando o Kodi. A decisão de provedor não usa a classificação nesta edição.

Pendente no aparelho: instalação sobre dados existentes, vídeo e áudio reais, controles/spinner em celular e TV, retorno real das sete categorias, confirmação de zero SDK/requests AdMob via logs e entrega/contabilização do spot no provedor. Não foram executados anúncios reais nem enviadas chamadas/pixels de produção neste build.

**Não se afirma que o padrão 11–13 impressões foi resolvido.** O diagnóstico do cap/inventário continua inconclusivo sem logs do aparelho e evidências do fornecedor. Esta edição corrige a regressão reproduzida e permite validação prática de VAST nos Androids móveis; não muda a frequência da ClickAdilla.

## Evidências
'''
for name in ('preservation.json','native-preservation.json','provider-hook-preservation.json','baseline-regression.txt',*counts,'category-device-cases.json','terminal-cases.json','smart_ads.py.diff','selection_vast.py.diff','ads_admob.py.diff','DeviceAdGate.smali.diff','AppOpenActivity.1.smali.diff','PreRollActivity.1.smali.diff','signature.txt','badging.txt'):
 text+=f'- [{name}]({url}{name})\n'
(out/'INSTALLATION.md').write_text(text);(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
print('::notice title=All Android VAST validation evidence::'+json.dumps({'sha256':p['apk_sha256'],'tests':46,'category_device_cases':42,'vip_matrix_cases':42,'native_classes_changed':n['changed_classes'],'physical_tests':False,'production_vast_requests':0,'commit':commit}))
