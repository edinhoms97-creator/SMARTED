# Tentativa anterior: proteção do vigia durante VAST

> **Resultado informado pelo usuário: não resolveu.** O anúncio da TV ao vivo continua sendo interrompido. Este APK não deve ser apresentado como correção confirmada. Os testes abaixo demonstram somente o conflito simulado do vigia, não a causa do problema no aparelho. A comparação posterior confirmou que VOD e TV ao vivo já usam o mesmo reprodutor VAST; ver `LIVE_VOD_VAST_COMPARISON.md`.

## Entrega

- [Download direto do APK universal ARM32/ARM64](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-original-ads-46471447379-1/SMARTEDTV-universal.apk)
- [Release e auditorias completas](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-original-ads-46471447379-1)
- [Build/testes concluídos com sucesso](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46471447379)
- Commit do APK: `b69c66fb40e7842c1048ce5af186b87840bda5f7`.
- SHA-256: `a111662c26897089ddbed4c727f6e5c870f8a14df271beacc1242e922490fe57`.
- Tamanho: 263.226.677 bytes.

## Base e escopo

Base exclusiva: versão 46466727859, indicada pelo usuário como perfeita em VOD; SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`. Nenhum patch anterior foi reaplicado. Cópia original somente leitura no artefato do build.

**Único arquivo de aplicação alterado:** `assets/addons/service.smarted.bootstrap/ao_vivo.py`. **Única função alterada:** `vigiar`.

A inspeção da base identificou uma recuperação de imagem de TV ao vivo independente do ciclo VAST: após seu prazo original de 12 segundos, podia aplicar o fallback e executar PlayMedia do canal salvo, mesmo enquanto o anúncio estava ativo. Isso pode interromper o anúncio e produzir o retorno prematuro observado. O teste controlado reproduziu esse conflito; não se trata de diagnóstico obtido por log da TV do usuário.

A função agora abandona a checagem quando o monitor já está em VAST e serializa somente a recuperação final com o mutex `_vast_lock` existente, sem aguardar aquisição. Uma nova conferência do estado sob o lock fecha a corrida no instante da retomada. O código original do monitor continua responsável por executar o VAST, restaurar o canal e iniciar novo vigia. Não foram acrescentados timers, duração mínima ou eventos de tracking.

**Inalterados:** conclusão/callbacks e timeouts VAST, VOD filmes/séries, retomada VOD, Clickadilla/tracking, Wrapper/InLine, URL/macros/configuração, frequência, AdMob, player nativo, UI/skin, Manifest, DEX, bibliotecas e demais funcionalidades.

## Evidências

- 10 testes controlados passaram tanto localmente quanto no CI com as definições dos módulos extraídos do APK-base exato.
- Antes: o vigia reabre o canal em 2,1 s de um anúncio simulado de 4 s; resultado `pulado`, sem `complete`.
- Depois: sem reabertura pelo vigia, quartis e `complete` em 4 s, seguidos de uma única restauração do canal.
- Os prazos de teste foram reduzidos para acelerar a reprodução; o prazo real de 12 s e o passo de 0,5 s não foram alterados.
- Erro, timeout e anúncio sem início mantêm recuperação limitada; não disparam `complete` artificialmente.
- Regressão VOD pareada: resultados, eventos e tempo idênticos entre antes/depois para conclusão, erro, timeout e não-início.
- Testes de corrida com mutex real, início tardio e liberação em exceções; recuperação original do canal fora de VAST preservada.
- `npm run verify` passou, inclusive os testes anteriores.
- Inventário do APK assinado: **1 entrada alterada, 8.051 entradas de aplicação idênticas**. Assinaturas ZIP são excluídas da comparação de conteúdo porque o APK é reassinado. Inventário individual `all-entries.json` e diff `ao_vivo.py.diff` anexados à release.
- Reempacotado, alinhado a 16 KB e reassinado; o build verificou igualdade do certificado SHA-256 com a base, além de assinatura válida e ambas as ABIs.

As evidências reduzidas estão em `docs/evidence/live-vast-completion/`. Os testes usam player/clock/callbacks controlados: **não comprovam anúncio real chegando ao final em TV física, conteúdo real nem aprovação no painel Clickadilla**. Nenhum tracking de produção foi enviado pelos testes. [A checagem Android adicional](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46471811657) instalou e iniciou o APK de SHA acima no Android 11/API 30, com tradução ARM: instalação `Success`, abertura `Status: ok`, processo ativo e tempo de abertura fria de 2.286 ms. Os hashes dos módulos de anúncios extraídos no cache foram conferidos. Não foram executados ciclos de conteúdo; isso não prova reprodução de anúncio/canal real. O log também registrou o vigia original da tela de boas-vindas vencendo seu prazo antes de ela carregar, como já ocorrera na base; nenhuma alteração de inicialização foi feita. Os caminhos alternativos de módulos no perfil Kodi estavam ausentes (os hashes conferidos são os do cache extraído). Resultado completo em `android-exact-apk.json`.

## Arquivos de implementação/infraestrutura

Além do único arquivo interno do APK, o commit do build adiciona/ajusta: `tools/patch_live_vast_completion.py`, `tools/build_live_vast_completion.sh`, `tools/test_live_vast_completion.py`, `tools/fixtures/live-vast-current-contracts.json`, `tools/live_vast_notes.py`, `tools/verify.sh` e `.github/workflows/build-universal-apk.yml`. A inspeção anterior somente leitura está no commit `d5fdf77`; documentação/evidências posteriores não modificam o APK.

Nenhum merge ou sobrescrita da distribuição oficial foi feito. Se houver conflito de instalação, não desinstale nem limpe os dados; este pacote preserva o certificado e a versão da base.
