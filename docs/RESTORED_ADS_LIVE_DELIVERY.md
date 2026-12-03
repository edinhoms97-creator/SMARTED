# Entrega: motor original restaurado; retorno exclusivamente live

**[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-restored-ads-live-46548440171-1/SMARTEDTV-universal.apk)**

- Commit-base: `b9cf4f135ea1577553f7cc51d64329860192d9be` (código funcional anterior à implementação 97e16a6).
- Commit da correção/APK: `cd79319d50581237db7629160b719a8317c3a9f8`.
- SHA-256: `d9f5317d3279c5a4e07a14ddd831d0a0bfd793e25325afe792471f0d45de521c`, confirmado também pelo digest do asset no servidor GitHub.
- Tamanho: 263.247.355 bytes; universal ARM32/ARM64; mesmo certificado da base; assinaturas v1/v2/v3 e alinhamento 16 KB verificados.
- [Build, auditoria, ensaio e publicação 46548440171](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46548440171): aprovado. O APK entregue é o mesmo executado no ensaio, sem reempacotamento posterior.

## Resultado efetivo dos testes — sem confundir build com reprodução

Suíte de regressão `npm run verify` aprovada localmente e no CI (com skips históricos explícitos); 9 testes novos aprovados. Comparação offline de todos os arquivos dos três APKs aprovada.

### Kodi nativo no emulador Android

| Ciclo | Identidade na entrada | Impressão HTTP local | Complete HTTP local | Reabertura nova | Reprodução do canal |
|---|---|---:|---:|---|---|
| Live 1 | live confirmado | 1 | 1 | 1 chamada, após complete/liberação | AVStarted, 320 px, h264, +0,637 s |
| Live 2 | live confirmado | 1 | 1 | 1 chamada, após complete/liberação | AVStarted, 320 px, h264, +0,618 s |
| Live 3 | live confirmado | 1 | 1 | 1 chamada, após complete/liberação | AVStarted, 320 px, h264, +0,598 s |
| Outro canal depois | outro live confirmado | 1 | 0 | ciclo não terminou na janela desse passo | nova solicitação/start/quartis observados |
| VOD antes | VOD confirmado | 1 | 0 | não aprovado | travamento no fixture |
| VOD depois | **não era VOD na entrada** | 1 (live residual) | 0 | **teste VOD inválido** | operação live anterior interferiu |

**Três ciclos live aprovados**, cada um com UMA entrada VAST, UMA impressão e UM complete recebidos, sem segundo anúncio na reabertura. A ordem registrada foi complete original → liberação do anúncio → nova chamada de reprodução → canal com vídeo/progresso. A nova seleção posterior solicitou anúncio sob o monitor original. Não se afirma que esse quarto anúncio concluiu.

**VOD não recebeu aprovação nativa de ciclo completo.** O teste antes reproduziu anúncio/start mas travou no laboratório. A revisão dos eventos mostra que, no passo rotulado vod-after, um ciclo live pendente restaurou lab-live-next; a próxima entrada era lab-live-next, não lab-vod. Portanto o receipt timeout-anuncio rotulado vod-after no relatório bruto NÃO é evidência de um VOD testado. A limitação é explicitamente corrigida no relatório revisado e nos eventos de propriedade do ensaio. Não se altera o motor nem o VOD para maquiar esse resultado. A garantia de preservação de código é comprovada por hashes integrais; não é equivalente a confirmação física de funcionamento do VOD.

**Tracking:** impressões recebidas uma vez por requisição identificada no servidor local, inclusive nos três live completos. Isso comprova o envio no ensaio controlado, **não a contabilização real no painel Clickadilla**. Nenhum pixel de produção foi enviado para simular aprovação. TV física, catálogo real e painel do provedor **não testados**.

## Comparação dos arquivos do APK

Versus base funcional: **8.052 entradas byte a byte preservadas**. Somente `assets/addons/service.smarted.bootstrap/vast_live.py` (duas inserções no wrapper live) e novo `live_return.py` diferem.

Versus APK rejeitado 97e16a6:
- `smart_ads.py`: removidas TODAS as guardas/imports novos e override de janela; arquivo integralmente restaurado da base funcional.
- `live_reopen.py`: removido do APK.
- `vast_live.py`: wrapper substitui a dependência desprotegida anterior pela orquestração mínima e protegida. Reprodução/callbacks/tracking/watchdogs VAST permanecem exatos.
- `live_return.py`: helper exclusivamente live, sem token/hook/mutação do motor compartilhado.

Os hashes integrais de smart_ads.py, ads_vast.py, ads_regra.py e ao_vivo.py são iguais aos da base, registrados em `docs/evidence/restored-ads/ad-behavior-comparison.json`. As demais entradas — VOD/AdMob, Manifest/DEX/player, skin/UI e recursos — são preservadas pelo inventário ZIP. Os diffs de 97e16a6 e o diff mínimo atual estão anexados à release.


## Base usada e escopo

Estado imediatamente anterior à implementação de reabertura: commit `b4f818b` (documentação); o código e APK funcional de anúncios correspondente foram publicados no commit **`b9cf4f135ea1577553f7cc51d64329860192d9be`**, release `smarted-live-callback-46532120419-1`, SHA-256 **`fb26613b9d78160f6ca6f843619832074e44ef7c0dc89def32be19dd8fb8705e`**.

O novo APK parte diretamente DESSE binário funcional, não do APK `97e16a6`. Nenhuma alteração de versões externas, de VOD ou de outros patches é importada. O conteúdo do módulo de reprodução VAST corresponde exatamente ao já publicado nessa base; o usuário a confirmou como concluindo os anúncios. A confiança nessa base é distinta de uma alegação de aprovação física da correção atual.

## Comparação exata: o que 97e16a6 havia mudado

A auditoria usa os três APKs exatos (base funcional, 97e16a6 rejeitado e candidato atual), compara todas as entradas ZIP e verifica hashes. O relatório bruto é `ad-behavior-comparison.json` na release, junto com os diffs rejeitados.

1. **Monitor compartilhado `smart_ads.py`:** imports e guardas `monitor_event` foram inseridos ANTES das guardas `_em_vast` originais em `onPlayBackStarted`, `onAVStarted`, `onPlay`, `onPlayBackStopped`, `onPlayBackEnded`. Isso tornou qualquer stream dependente do módulo novo, inclusive VOD/AdMob. Os imports não tinham um tratamento local de exceção; uma falha impedia o callback original.
2. As guardas podiam retornar antes do incremento original de sessão, da decisão de anúncio e da limpeza de estado; escreviam no global `_ultima_sessao`. Portanto houve mudança do CICLO DE DECISÃO, mesmo sem mudar o sender de pixels.
3. `_ciclo_vast` passou a condicionar sua janela original de retorno de 18 s a `_live_reopen_window_handled`, introduzindo a política adicional de token/phase. Esse não era o monitor original solicitado pelo usuário.
4. **Wrapper live `vast_live.py`:** import/captura de canal antes de `vast.exibir`, sem isolamento de exceção. Um erro na captura/importação podia impedir a requisição/carregamento VAST original. Um teste reproduz a ausência de requisição nesse caminho e a compara com a nova proteção.
5. **Não houve mudança direta em** parser/Wrapper/InLine, URL/configuração, seleção de criativos, sender de impressão/complete, função `reproduzir_live`, callbacks do observador do anúncio ou watchdogs de anúncio. Sua execução podia ser afetada indiretamente pelos itens anteriores.

Essas são diferenças verificadas e caminhos de falha reproduzíveis. **Sem trace do aparelho da reclamação, não se afirma qual deles foi a causa única da falha física.**

## Restauração implementada

- `smart_ads.py`, `ads_vast.py`, `ads_regra.py`, `ao_vivo.py`: **byte a byte iguais à base funcional**. Não apenas AST equivalente: hashes completos devem ser idênticos, caso contrário o build falha.
- O módulo anterior `live_reopen.py` NÃO é incluído no novo APK. Não há guarda/import dele nos callbacks, token de isenção, monkeypatch/substituição de métodos nem novas atribuições a globais do motor.
- `vast_live.reproduzir_live` e todo código fora de duas inserções no wrapper live são textualmente idênticos à base. Remover essas duas inserções reproduz o arquivo original completo. Tracking/impression/start/complete/Clickadilla, request, seleção, Wrapper/InLine, macros/configuração, duração/watchdogs e recuperação original por erro/no-fill/timeout são preservados.
- VOD e AdMob não passam pelo helper live e mantêm os módulos originais. Manifest, player/DEX, skin/UI, recursos e demais entradas APK não são alterados.

## Orquestração live mínima — sem alterar o motor compartilhado

Somente o wrapper `exibir_e_devolver_live` guarda o item original do canal (captura protegida contra exceção), chama a função VAST ORIGINAL com os MESMOS argumentos e, após `concluido` com fim nativo confirmado/complete original, delega ao novo `live_return.py`.

O helper encerra o player do anúncio, confirma a inatividade, monta nova playlist com um único item original e faz UMA chamada de reprodução. Preserva URL completa/query/headers/propriedades inputstream; se há uma rota original do provedor realmente guardada, pode reabri-la sem inventar endpoints nem substituir hosts. Não usa seek/posição anterior, não repete tentativas. Só declara reprodução confirmada com callback AVStarted, largura numérica de vídeo e relógio avançando, não com sumiço de loading. Falhas são logadas; `onPlayBackError` remete ao erro nativo de demux/transport, sem mascarar como sucesso.

**Como não repetir anúncio:** a nova abertura ocorre DENTRO da mesma chamada original de `abrir_anuncio`/`_ciclo_vast`, enquanto `_em_vast` já está True desde antes do anúncio. Os callbacks ORIGINAIS já ignoram o retorno durante essa operação. Não há necessidade técnica de alterar componente compartilhado. Ao finalizar, o finally ORIGINAL faz a limpeza e aplica EXATAMENTE a política anterior de retorno. A janela anterior de **18 s vinculada à chave do canal** é preservada, não expandida, reduzida ou substituída. Outra chave/canal sai dessa janela e segue a regra original. Não se promete uma nova regra de anúncios para reseleções idênticas dentro da janela original: isso alteraria o comportamento anterior que o usuário exigiu restaurar.

Todos os waits são no worker. Limites de liberação de 6 s e confirmação de 20 s pertencem à operação de reabertura, não são mudanças da duração/watchdogs VAST.

## Testes controlados e comparação

`npm run verify` e 9 regressões novas aprovadas: reprodução do bloqueio de requisição no wrapper rejeitado; falha de captura/import não impede o pedido original na correção; monitor ORIGINAL faz decisão normal em live e VOD; original `_em_vast` cobre só a operação ativa; troca posterior para outro canal volta à decisão original; nenhum token/hook/alteração de janela; 3 reaberturas com URL/parâmetros preservados e uma única chamada; falhas nativas/ausência de vídeo não são sucesso.

Esses testes são controlados, não prova de execução física nem contabilização do provedor. Auditoria CI usa o APK completo exato, não somente os contratos selecionados dos testes locais.

## Arquivos da implementação no repositório

- `android-build/live-orchestration/live_return.py`
- `tools/patch_live_orchestration.py`, `tools/build_live_orchestration.sh`
- `tools/test_live_orchestration.py`, `tools/audit_ad_restore.py`
- `tools/native_live_orchestration_script.py`, opção explícita em `tools/native_live_vast_probe.py`
- `tools/live_orchestration_results.py`, `tools/live_orchestration_notes.py`
- `tools/verify.sh`, `.github/workflows/build-universal-apk.yml`

As ferramentas de ensaios/patches anteriores foram mantidas somente como histórico e testes; NÃO são executadas para gerar o novo APK. Só o builder novo e sua lista estrita de duas entradas podem compor esta release.
