#!/usr/bin/env python3
"""Only after exact signed-byte tests and real Dropbox download verification."""
import json,os
from pathlib import Path
w=Path('.cache/live-admob-dropbox');out=w/'release'
r=json.loads((out/'preservation.json').read_text());d=json.loads((out/'dropbox-download.json').read_text());n=json.loads((out/'native-preservation.json').read_text())
for file,count in [('live-dropbox-tests.txt',18),('vip-regression-tests.txt',9),('vast-regression-tests.txt',4)]:
 text=(out/file).read_text();assert 'Ran %d tests'%count in text and '\nOK' in text and 'skipped' not in text,file
assert 'PASS 7 controlled Dropbox native update policy cases' in (out/'update-policy-tests.txt').read_text()
assert d['matches_connected_account_revision'] and d['download_http_200'] and not d['github_requested']
assert n['signed_dex_matches_intended'] and n['all_unrelated_native_classes_and_methods_preserved']
commit=os.environ['GITHUB_SHA'];tag=os.environ['TAG'];run=os.environ['GITHUB_RUN_ID']
text=f'''# SMARTEDTV — somente retorno live AdMob e três ações Dropbox do Welcome

## Entrega
- [SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit: `{commit}`
- Build/auditorias: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Base funcional preservada: `smartedtv-final-device-ads-1`, SHA `{r['base_sha256']}`.
- Mesmo pacote, versão interna, certificado, assinaturas v1/v2/v3 e ABIs ARMv7/ARM64. Alinhamento verificado.

## Retorno de canal após AdMob
O fluxo anterior de Retomada guardava estado, mas vigiava foco/player e podia cancelar o estado no callback Stopped durante a activity AdMob. Não recebia um terminal correlacionado da SDK. A correção estende o Retomada existente apenas quando o estado é live e o roteador já escolheu AdMob; VOD segue seu caminho anterior. A seleção atual e o ListItem/rota original são capturados em memória pelo capture existente do retorno live, sem editar esse helper VAST.

Um sinal JSON pequeno, com token por oportunidade, liga os callbacks nativos da mesma activity ao estado guardado. Somente dismiss real é reconhecido como encerramento do anúncio; erro/fechamento/timeout são falhas/liberação, nunca conclusão simulada ou comprovação de visualização integral. Há um único arquivo de sinal, sem URL ou credencial. A activity de VOD não recebe token e os novos hooks não fazem nada nesse caso.

O canal só é reaberto depois do terminal e de Kodi ter foco. O player anterior é parado e há duas amostras idle antes do único fresh-open da mesma rota/ListItem; sem seek no live. Re-resolução plugin reutiliza `selection_vast.resume_route`, preservando o token de seleção existente; nova seleção manual não leva essa marca. O módulo compartilhado permanece intacto. A identidade da seleção é conferida durante espera/teardown e antes do play, impedindo reabrir canal de uma seleção antiga. A marca de retorno existente evita novo anúncio nos callbacks de retorno; nova seleção manual, inclusive do mesmo canal/URL, volta ao fluxo normal. SDK carregado atrasado verifica token/cancelamento antes de show. Não há mudança de IDs/configuração AdMob, frequência global ou roteamento/classificação.

## Dropbox real, sem GitHub nas três ações
Arquivo confirmado no conector: `/SMARTEDTV UNIVERSAL/SMARTEDTV.apk`, id `id:Px-VwVMqrn8AAAAAAAAAMg`, revisão `016612000089f9e00000003401bbf21`. Link público, download permitido, sem senha.

- Clique no botão 121/Compartilhar: ACTION_SEND com o link `https://www.dropbox.com/scl/fi/ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk?rlkey=z59708sngkysw0c1ntmmur6lv&dl=0`
- Baixar/obter atualização: mesmo arquivo com `dl=1`.
- Não é usado o link temporário de quatro horas. Falha no Dropbox não chama GitHub.
- Atualizar reutiliza o downloader streaming de `vip.py`, que permanece byte a byte intacto, e a activity/provedor/instalador Android já existentes. Apenas a ação explícita Welcome recebe preflight nativo de package/version/signing certificate; arquivo errado, assinatura diferente ou downgrade são bloqueados. Nenhuma instalação silenciosa.

### Binário Dropbox conferido
- HTTP 200; {d['bytes']} bytes; SHA `{d['sha256']}`.
- Dropbox content_hash `{d['dropbox_content_hash']}` coincide com a revisão do conector.
- APK verificado por apksigner, pacote `smartedtv.full`; assinatura compatível com a base: **{d['certificate_matches_base']}**. Badging e assinaturas anexos. Certificado diferente bloqueia a instalação desse arquivo; a segurança não é contornada. O usuário autorizou finalizar e substituirá o arquivo Dropbox após esta release.
- Redirecionamentos observados somente em hosts Dropbox: {', '.join(d['redirect_hosts']) or 'nenhum'}.

**Conforme autorização do usuário, o arquivo existente no Dropbox não foi sobrescrito pelo agente: o usuário enviará o APK desta release para a mesma pasta/nome.** Esta publicação é uma nova release universal GitHub, como solicitado. O conteúdo do Dropbox continua sendo a revisão acima; não é declarado idêntico a esta nova release. Se for mais antigo que o instalado, Atualizar bloqueia downgrade e informa isso, em vez de instalar o arquivo errado. O link continuará servindo futuras revisões quando o titular substituir o conteúdo do mesmo arquivo.

## Arquivos alterados dentro do APK
'''+''.join('- `'+p+'`\n' for p in r['changed'])+f'''
No DEX, somente métodos autorizados de AdTela, PreRollActivity$1, PreRollActivity$1$1 e AtualizaActivity, mais helpers AdMobLiveResult/DropboxUpdate (e lambdas geradas). {n['unchanged_classes']} classes e métodos não autorizados permanecem semanticamente iguais no DEX assinado redecodificado.

VIP/licenças, inicialização/Home, runtime hygiene, Brazuca/categorias/Favoritos, VOD, VAST/engine/tracking/macros, classificador, IDs/configuração AdMob, manifesto, recursos, imagens, player/libs e demais entradas são preservados. A auditoria exige a lista exata de alterações: {r['preserved_entries']} entradas inalteradas, nenhum arquivo removido. Diffs completos dos métodos Python e nativos anexos.

## Verificações executadas e limites
- 18 testes controlados com o Python real do APK: dismiss/foco, seleção antiga/nova durante espera e teardown, falha/fechamento/timeout sem conclusão falsa, sinal de outro token, retorno sem duplicação nos callbacks reais do monitor, nova seleção manual do mesmo canal/URL, preservação de item/headers/resolver, stop sob anúncio, cancelamento, falta de foco, retomada VOD e igualdade dos métodos não autorizados.
- 7 casos JVM da política nativa de atualização: pacote correto/incorreto, versão nova/igual/antiga, assinatura diferente, ausente ou vazia. Não são instalações Android reais.
- 9 regressões VIP e 4 regressões VAST com funções reais e Kodi/backend/media simulados; não enviam anúncios de produção.
- Download público real Dropbox, content_hash, assinatura/pacote do arquivo; assinatura/alinhamento/pacote/ABIs e inventário do APK final; auditoria de todos os métodos/classes do DEX redecodificado.

**Não executados em aparelho:** exibição AdMob real seguida de retorno, sequência de canais reais, reprodução VOD/VAST real e toques/compartilhamento/instalação Android. Os testes de código não são apresentados como aprovação física. O download Dropbox e a auditoria criptográfica são verificações reais, não mocks. Não se afirma resolução de outros problemas fora dos dois ajustes solicitados.

Instalar como atualização, sem desinstalar ou limpar dados. Nenhuma release anterior foi sobrescrita.
'''
(out/'INSTALLATION.md').write_text(text)
(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
for file in w.glob('*.diff'):(out/file.name).write_bytes(file.read_bytes())
print('::notice title=Scoped delivery identity::'+json.dumps({'commit':commit,'sha256':r['apk_sha256'],'changed':r['changed'],'physical_device_tests':False}))
