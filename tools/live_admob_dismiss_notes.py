#!/usr/bin/env python3
"""Generate delivery identity only after all signed-APK gates pass."""
import json,os
from pathlib import Path
w=Path('.cache/live-admob-dismiss');out=w/'release'
r=json.loads((out/'preservation.json').read_text());n=json.loads((out/'native-preservation.json').read_text())
for file,count in [('live-dismiss-tests.txt',20),('vip-regression-tests.txt',9),('vast-regression-tests.txt',4)]:
 text=(out/file).read_text();assert 'Ran %d tests'%count in text and '\nOK' in text and 'skipped' not in text,file
assert 'AssertionError: 0 != 1' in (out/'baseline-reproduction.txt').read_text()
assert 'PASS 16 actual Java transport lifecycle assertions' in (out/'native-lifecycle-tests.txt').read_text()
assert n['signed_dex_matches_intended'] and n['all_unrelated_native_classes_and_methods_preserved']
commit=os.environ['GITHUB_SHA'];tag=os.environ['TAG'];run=os.environ['GITHUB_RUN_ID']
url=f'https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/'
text=f'''# SMARTEDTV — correção final, somente retorno live depois do X do AdMob

## APK universal assinado
- [Download direto]({url}SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit exato: `{commit}`
- CI: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Base: `smartedtv-live-admob-dropbox-2`, SHA `{r['base_sha256']}`.
- Mesmo pacote `smartedtv.full`, certificado, versão interna e ABIs ARMv7/ARM64. Assinaturas v1/v2/v3, alinhamento e identidade comparados à base. Instalar por cima, sem desinstalar nem limpar dados.

## Causa identificada e reprodução
O worker live esperava `xbmc.getCondVisibility('System.HasFocus')`, uma condição não suportada no Kodi desta base. O próprio watchdog AdMob existente documenta que ela retorna False; o código Kodi Omega não define esse booleano em System. O teste controlado executa o método real da base, entrega dismissal correto e mantém a condição em False: o canal não abre (0 plays em vez de 1). O mesmo teste com o APK corrigido abre uma única vez. `baseline-reproduction.txt` contém essa falha **intencional da base**, não uma falha do APK final.

## Correção estritamente live
O bridge `AdMobLiveResult` já existente continua recebendo `onAdDismissedFullScreenContent`, que corresponde ao fechamento pelo X. Ele não confunde fim de duração, impressão ou `shown` com conclusão. O resultado só libera a retomada quando também recebe a destruição real da activity hospedeira, após o `super.onDestroy`, e observa `Main.onResume` + `Activity.hasWindowFocus()` nativos. Nenhum método da Main é alterado: há um observador temporário apenas durante a oportunidade live, removido ao liberar, cancelar, trocar seleção ou expirar o limite.

O mesmo Retomada preserva seleção, rota e ListItem capturados pelo helper live usado como referência VAST. Mantém o teardown/duas amostras idle e fresh-open de uma playlist de um item. O retorno interno reaproveita `selection_vast.resume_route`, sem alterar o módulo compartilhado. Callbacks Stopped atrasados não descartam o estado live pendente durante a volta. Tokens antigos não podem reabrir outro canal; seleção manual segue o fluxo normal existente. Nada muda na frequência, IDs, SDK ou classificação.

Falha/fechamento inesperado só libera o canal depois da liberação/foco reais e é registrado como falha, não como conclusão. Se os sinais de liberação nunca chegarem, o limite existente de 15 minutos cancela a oportunidade sem simular dismiss nem abrir player atrás de outra activity. Uma seleção manual nova invalida imediatamente a espera antiga.

## Escopo auditado no APK
'''+''.join('- `'+p+'`\n' for p in r['changed'])+f'''
Somente **duas entradas** alteradas; {r['preserved_entries']} entradas inalteradas e nenhuma removida. No Python mudam apenas `_live_receipt`, `live_stop_owned` e `_vigiar_ao_vivo`. No DEX, apenas o transporte existente AdMobLiveResult, o observador interno Watch e o hook de liberação em AdTela.onDestroy. {n['unchanged_classes']} classes nativas existentes, mais todos os métodos não autorizados, preservados semanticamente após redecodificar o DEX assinado.

**Intactos:** VIP/licenças, VAST/engine/tracking/macros, filmes/retomada AdMob VOD, smart_ads.py, Brazuca, Home, favoritos, perfil, classifier, IDs AdMob, checkout, navegação, Dropbox/Welcome, manifesto, recursos e libs. Todos são bloqueados pela comparação ZIP/DEX. Não houve reconstrução de recursos ou do app.

## Evidências executadas
- 20 testes controlados usando Python do APK assinado: X seguido de liberação/foco nativos, falso System.HasFocus, canal/rota/ListItem exatos, três canais distintos em sequência, troca durante espera e teardown, callback de token antigo, ausência de anúncio duplicado, seleção manual igual usando monitor e frequência reais, erro/fechamento, cancelamento/timeout sem conclusão falsa e retomada VOD.
- 16 asserções JVM executam o código Java real do bridge com doubles explícitos de ciclo Android: VOD no-op; tokens; shown não conclui; dismissal antes da destruição não libera; Main pausada ou sem foco não libera; callback tardio não sobrescreve; falhas não simulam dismissal; limpeza do observador. Não são callbacks de uma SDK real.
- 9 regressões VIP e 4 VAST usando código real com backend/Kodi/media controlados, sem requests de anúncios de produção.
- Auditorias reais: assinatura/certificado, alinhamento, pacote/ABIs, inventário ZIP e DEX assinado redecodificado. Diffs e logs completos anexos.

## Limite para homologação de produção
**Não houve aparelho Android nem AdMob real nesta execução.** Não é possível afirmar que o toque no X, vídeo do canal, alternância real entre canais ou filmes/VAST foram homologados fisicamente. A correção passa nos gates automatizados; a aprovação final de produção requer testar este APK em celular Android real. Não se declarou reprodução física nem aprovação que não ocorreu. Nenhuma outra frente de alteração foi aberta; nenhuma release anterior foi sobrescrita.

## Diffs e evidências
'''
for file in ['ad_return.py.diff','AdTela.smali.diff','AdMobLiveResult.smali.diff','AdMobLiveResult.Watch.smali.diff','baseline-reproduction.txt','live-dismiss-tests.txt','native-lifecycle-tests.txt','vip-regression-tests.txt','vast-regression-tests.txt','preservation.json','native-preservation.json','signature.txt']:
 text+=f'- [{file}]({url}{file})\n'
(out/'INSTALLATION.md').write_text(text);(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
for file in w.glob('*.diff'):(out/file.name).write_bytes(file.read_bytes())
print('::notice title=Final live dismissal identity::'+json.dumps({'commit':commit,'sha256':r['apk_sha256'],'changed':r['changed'],'physical_device_tests':False}))
