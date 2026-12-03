#!/usr/bin/env python3
"""Final release evidence for provider-policy restoration only."""
import json,os
from pathlib import Path
w=Path('.cache/restore-mobile-admob');out=w/'release'
p=json.loads((out/'preservation.json').read_text());n=json.loads((out/'native-preservation.json').read_text());rows=json.loads((out/'device-cases.json').read_text())
for name,count in {'policy-preservation-tests.txt':15,'vip-tests.txt':9,'engine-ui-tests.txt':4,'admob-return-tests.txt':18}.items():
 text=(out/name).read_text();assert 'Ran %d tests'%count in text and '\nOK' in text and 'skipped' not in text,name
assert len(rows)==17 and all(r['selected_network']==r['expected'] for r in rows)
assert not p['added'] and not p['removed'] and n['changed_classes']==['smartedtv/full/DeviceAdGate.smali'] and n['all_callbacks_unchanged']
tag=os.environ['TAG'];commit=os.environ['GITHUB_SHA'];run=os.environ['GITHUB_RUN_ID'];url=f'https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/'
text=f'''# SMARTEDTV — AdMob móvel restaurado; VAST estabilizado preservado

## APK
- [Download direto]({url}SMARTEDTV-universal.apk)
- SHA-256: `{p['apk_sha256']}`
- Commit: `{commit}`
- CI: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}

## Base exata validada pelo usuário
Entrada: `smartedtv-vast-todos-validacao-1`, SHA-256 `{p['base_sha256']}`. O CI baixa esse APK físico e verifica seu hash antes de aplicar a única mudança autorizada: restaurar AdMob móvel. Não se usa uma versão anterior no lugar do APK que o usuário confirmou como funcional.

## Política final
| Dispositivo | Provedor |
|---|---|
| Celular Android | AdMob original |
| Tablet Android convencional | AdMob original |
| Android TV / Smart TV | VAST ClickAdilla |
| TV Box, inclusive ROM declarada tablet | VAST ClickAdilla |
| TV Stick / Fire TV | VAST ClickAdilla |
| Projetor Android | VAST ClickAdilla |

A classificação de hardware existente não foi alterada. Dispositivo desconhecido continua no caminho conservador VAST. Não há fallback entre provedores. VIP continua eliminando todos os anúncios pelos mesmos controles existentes.

## Comparação obrigatória antes da publicação
**Somente três arquivos do payload diferem do APK validado:**
'''+''.join('- `'+x+'`\n' for x in p['changed'])+f'''
1. `smart_ads.py`: somente `motor_anuncio` volta à função original de escolha exclusiva por dispositivo. Todo o restante do texto do módulo, inclusive callbacks/integração de episódios, foi comparado e permaneceu idêntico.
2. `ads_admob.py`: somente `ENABLED = False` → `ENABLED = True`. IDs, configurações e demais linhas intactos.
3. `classes4.dex`: somente a classe `DeviceAdGate`, nos métodos `allowed` e `authorize`, deixa de retornar falso antecipadamente. Foi removido exclusivamente o bloqueio temporário; o código original de autorização/classificação já preservado no APK volta a executar. Os callbacks AdMob da última base não foram modificados, nem os demais {n['unchanged_classes']} arquivos de classe do DEX.

**{p['preserved_entries']} entradas preservadas; nenhuma adicionada ou removida.** A auditoria exige igualdade exaustiva de todos os caminhos fora desses três e roundtrip do DEX assinado. `selection_vast.py` inteiro permanece byte a byte igual: correção de identidade, handoff e retorno dos episódios não foram tocados.

Motor/tag VAST (`https://vast.yomeno.xyz/vast?spot_id=1508180`), macros, tracking, watchdogs/timeouts, controles/spinner, retorno de conteúdo, VIP/licença/desbloqueio/checkout/QR, Brazuca/perfil/atualizações, categorias, Live, Home/interface/favoritos/navegação, addons, manifesto, recursos, bibliotecas, IDs e demais DEX permanecem iguais à base validada. Nenhuma dependência foi atualizada, nenhum dado/cache foi limpo e nenhum ajuste de rede/1.1.1.1/frequência ClickAdilla foi aplicado.

## Verificações aprovadas
**46 testes controlados:** 15 de política/preservação e regressão de seleção, 9 VIP, 4 de motor/UI e 18 de retorno AdMob. Os 15 incluem 17 cenários de classificação real com sinais simulados (celulares/tablets, TVs com touch, boxes com ROM tablet, sticks e projetores), entrada AdMob móvel sem VAST, entrada VAST de TV sem AdMob, VIP sem nenhum dos dois, política original de cache sem fallback e preservação das transições/retorno de episódios.

O APK assinado foi decodificado novamente. A auditoria confirmou somente dois métodos de política alterados na classe Gate, todos os callbacks e demais classes intactos. O provider de inicialização automática do Google continua desabilitado como no fluxo original; a inicialização móvel ocorre somente pela ponte explícita já existente.

## Assinatura e instalação
Mesmo pacote `smartedtv.full`, certificado, versionName/versionCode, minSdk/targetSdk e ABIs ARMv7/ARM64 da base validada. Assinatura v1/v2/v3 e zipalign verificados. Os pré-requisitos de atualização sobre a base foram preservados: instalar por cima, **sem desinstalar ou limpar dados**. Não se afirma instalação física nesta sessão; não houve tentativa de contornar assinatura diferente de APKs antigos.

## Transparência
A validação física da base VAST foi informada pelo usuário. Nesta entrega houve comparação de arquivos e testes controlados; **não houve instalação, inicialização de SDK AdMob nem anúncio real no nosso ambiente**. A confirmação de anúncios AdMob e instalação no aparelho permanece com o usuário. Não se altera nem se reabre a investigação da frequência de 11–13 nesta tarefa.

Publicação normal/final, distinta das anteriores. Nenhuma release anterior foi sobrescrita e nada foi enviado ao Dropbox.

## Evidências
'''
for name in ('preservation.json','native-preservation.json','device-cases.json','smart_ads.py.diff','ads_admob.py.diff','DeviceAdGate.smali.diff','policy-preservation-tests.txt','vip-tests.txt','engine-ui-tests.txt','admob-return-tests.txt','signature.txt','badging.txt'):
 text+=f'- [{name}]({url}{name})\n'
(out/'INSTALLATION.md').write_text(text);(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
print('::notice title=Mobile AdMob restore evidence::'+json.dumps({'sha256':p['apk_sha256'],'base_sha256':p['base_sha256'],'tests':46,'device_fixtures':17,'only_native_class':n['changed_classes'],'callbacks_unchanged':True,'physical_tests':False,'commit':commit}))
