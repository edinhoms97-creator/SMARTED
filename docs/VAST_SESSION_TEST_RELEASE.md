# Entrega — release de teste da sessão VAST

**Publicada como prerelease nova, sem sobrescrever versões anteriores.**

- [Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/smarted-vast-session-46730412689-1/SMARTEDTV-universal.apk)
- [Página da release](https://github.com/edinhoms97-creator/SMARTED/releases/tag/smarted-vast-session-46730412689-1)
- [CI que testou, gerou, assinou e publicou o mesmo binário](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46730412689)
- [Artefato técnico completo, incluindo verify.txt e logs Android](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46730412689/artifacts/15531663657)

O SHA-256 do APK informado pelo GitHub no asset publicado foi comparado ao SHA-256 calculado no CI: iguais. A versão Android continua **1.0.161 / code 2103147**, pacote `smartedtv.full`; a identificação nova é a tag da release de teste.

# SMARTEDTV 1.0.161 — correção de sessão VAST, release de TESTE

**Validação controlada; NÃO homologação de anúncios em dispositivo real.**

## Identidade
- Base exclusiva: `smarted-external-vigia-46691361022-1`.
- Base SHA-256: `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`.
- Origem da base: `d2e11f12d2d15c5b1e8748146c0973813de345a7`.
- Commit da correção/ferramentas: `4411c3788fa14a05d3e74db401b3d0ea4b60f166`.
- APK: `SMARTEDTV-universal.apk`.
- SHA-256 desta release: `88cc54c436385eefcfe673b9b72cb6df14b3bdc629fc87b8b02f3323f1002d3e`.
- Pacote/versão/code/ARM64+ARMv7 preservados, certificado original idêntico, v1/v2/v3 verificadas.
- Certificado SHA-256: `ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84`.

## Causa controlada e correção mínima
1. `_disparar` marcava `_em_vast=True` antes de `Thread.start`; erro de construção/start não liberava a flag. Agora devolve `False`, libera somente a posse correspondente e usa o cancelamento já existente de `mostrar_preroll`.
2. `_ciclo_vast` normalizava a identidade no `finally` ANTES de liberar a flag; exceção pulava a liberação. Agora a identidade capturada é preservada como fallback e a liberação fica num `finally` externo também para exceção inesperada. O cancelamento original é reutilizado; não há complete artificial.
3. Token de posse no MESMO monitor/lock impede worker antigo, worker já encerrado ou erro atrasado de start de alterar a sessão nova. Não há segundo player, novo timer para limpar flag ativa ou engine paralelo.
4. Guard de retorno de 18 s e regras originais preservados. Chave fallback não é wildcard, para não suprimir conteúdo diferente. Normalização por proxy continua pelo helper original no caminho normal.

## Payload alterado — somente duas entradas
- `assets/addons/service.smarted.bootstrap/smart_ads.py`: `MonitorPreRoll.__init__`, `_disparar`, `_ciclo_vast`.
- `AndroidManifest.xml`: somente `android:enabled=false` em sete componentes AdMob. Necessário porque a base original carregava módulos ads/measurement apesar do roteador Python VAST. SDK/classes/IDs são preservados para futura reativação; os entry points permanecem desabilitados nesta release.
- `8052` entradas preservadas byte a byte. Todos os DEX, recursos, ABIs, engine `ads_vast.py`, tracking, macros, tag Clickadilla/SpotID, `ads_regra.py`, retorno/player/helpers, vigia Live recuperado, VOD, VIP, checkout e layout sem alteração.
- A mudança foi aplicada sobre o APK recuperado, sem recompilar o app do zero ou reconstruir recursos. Assinatura refeita com a MESMA chave para manter identidade de atualização; assinatura criptográfica de um APK modificado necessariamente muda, certificado não.

## Testes ANTES da geração
- 15 testes de regressão: dois defeitos originais reproduzidos antes; depois falha de start e de normalização liberam a sessão; próxima seleção VOD/Live; retorno ao mesmo canal sem abertura duplicada; terminais modelados por retorno/exception; reentrada concorrente; worker antigo/encerrado; erro atrasado de start; fallback excepcional; gates binários do manifesto.
- 7 testes do probe original e 10 testes do driver; `npm run verify` concluído sem falhas. A suíte legada pode conter skips internos declarados em `verify.txt` no artefato; skips não são testes aprovados nem reprodução nativa.
- São doubles de Kodi/engine com workers Python reais, sem rede/pixels. Sucesso booleano NÃO é conclusão real. Timeout/falha/cancelamento modelados NÃO são timeout/falha/cancelamento de inventário real. Reinstanciar monitor NÃO é reiniciar Android.
- `apksigner`, `zipalign`, `aapt2`, identidade de pacote/versão/ABIs e comparação de TODAS as entradas do APK assinado executados após geração; somente as duas entradas autorizadas diferem.

## Android e limites
- Resultado de instalação/boot: `apk-launch-attempted-content-cycles-not-executed`. Consulte `native-boot-summary.json` para falhas/limites.
- Logs do processo do app disponíveis para triagem de bootstrap: `True`; linhas de ads/measurement detectadas nessa triagem: `0`. Ausência nesse recorte NÃO prova zero chamadas globalmente. Gates estáticos dos sete componentes conferidos no APK final.
- NÃO executados: ciclo real VOD/Live com anúncio, request/HTTP/XML/mídia reais, impressão/quartis/complete, retorno real sem duplicação, falha/timeout de anúncio seguido de outra seleção, alternância e reinício com repetição desses fluxos; TV física e contabilização do provedor.
- Limitações anteriores: catálogo Kodi expirou em 25 e 120 s, sem permitir seleção real. Não classificamos esse timeout RPC como falta de inventário ou defeito VAST.
- Esta release corrige defeitos comprovados em testes controlados; NÃO afirma que sejam a causa do relato Android original, ainda não reproduzida no catálogo real.

## Teste solicitado no aparelho
1. Filmes A/B/C; observar anúncio quando houver inventário e continuação do filme após fim/falha/timeout.
2. Canal A e retorno automático A SEM novo anúncio; canais B/C; depois outro filme.
3. Após cada falha/interrupção, selecionar outro filme e outro canal; repetir após reiniciar.
4. Registrar kodi.log/logcat e horários dos eventos; não presumir complete só porque o conteúdo voltou. Não há garantia de fill.

Nova prerelease autorizada para teste; nenhuma release anterior ou APK oficial foi sobrescrito.

## Evidências e resultados individuais

| Verificação | Resultado |
|---|---|
| Dois defeitos na fonte original antes do patch | Reproduzidos com erro controlado |
| Falha de start após patch → novo filme e canal | PASS controlado |
| Falha de normalização após patch → retorno A sem duplicado, canal B e filme B | PASS controlado |
| Terminais modelados: sucesso, falha, timeout, cancelamento, interrupção, exceção; VOD/Live e próxima seleção | PASS controlado; não são eventos reais do provedor |
| Callback duplicado durante worker | Uma abertura-double |
| Worker de geração antiga / geração já encerrada | Rejeitado sem alterar a nova sessão |
| Erro atrasado de start de uma geração antiga | Não limpa a flag da nova geração |
| Alternância VOD/Live e duas fases com monitor reinstanciado | PASS controlado; não é restart Android |
| Gate do manifesto: adicionar enabled=false ou substituir enabled existente | PASS em fixtures e no manifesto real do APK final |
| Compilação da fonte alterada, AST de todo código fora dos 3 métodos | PASS; sem mudanças fora do recorte |
| 15 regressões / 7 testes do probe / 10 testes do driver | PASS antes da criação do APK |
| npm run verify | Exit 0 no CI; skips legados permanecem declarados no verify.txt, não contados como aprovação nativa |
| Assinatura, alinhamento, leitura do manifesto, identidade/ABIs, todas as entradas ZIP | PASS após assinatura |
| Android do candidato: instalação e abertura da Activity | Success / Status: ok, cold launch, processo PID 5485 |
| Bootstrap de ads/measurement no recorte de log do PID do app | Zero linhas detectadas, com 7 componentes nativos desabilitados; não é prova global de zero chamadas em todos os dispositivos |
| VOD/Live/inventário/tracking reais, retorno ao canal, alternância e reinício com reprodução | NÃO EXECUTADOS; precisam do teste no aparelho |

### Diff e comparação

- [Diff completo do monitor no payload](evidence/vast-session-release/smart_ads.py.diff).
- [Alterações exatas dos sete gates nativos do manifesto](evidence/vast-session-release/manifest-admob-gates.json).
- [Comparação das entradas e dos 22 arquivos protegidos](evidence/vast-session-release/preservation.json): 21 desses arquivos permanecem idênticos; a única exceção é `smart_ads.py`, agora autorizada. `AndroidManifest.xml` é a segunda entrada alterada, somente nos gates AdMob.
- [Resultado individual das 15 regressões](evidence/vast-session-release/session-regressions.txt).
- [Assinatura original/final verificada](evidence/vast-session-release/signature.txt).
- [Resultado Android com limites explícitos](evidence/vast-session-release/native-boot-summary.json).
- [Metadados do asset publicado](evidence/vast-session-release/release-identity.json).
- [Diff completo das ferramentas e workflows](evidence/vast-session-release/tooling.diff).

### Arquivos de implementação no repositório

- `tools/patch_vast_session_cleanup.py`: transformação hash-pinned do monitor, gates binários AdMob e verificador restrito das duas entradas.
- `tools/test_vast_session_cleanup.py`: regressões antes/depois, posse de sessão, terminais e manifesto.
- `tools/vast_session_release_notes.py`: coleta de limites nativos e publicação de evidência, sem simular anúncio.
- `.github/workflows/release-vast-session-cleanup.yml`: testes antes de gerar, assinatura com chave existente, comparação integral, tentativa de boot e prerelease nova.
- `.github/workflows/build-universal-apk.yml`: somente rota exclusiva de despacho desse job; builds legados não são executados por esse modo.

O código de aplicativo é obtido exclusivamente do APK SHA-256 fixado; não foi substituído por uma versão equivalente nem por otimizações anteriores. O diff anexado permite reconstruir exatamente a alteração sobre essa fonte. Os quatro rascunhos antigos de navegação não foram incorporados.

A limitação do catálogo observada no diagnóstico anterior não foi corrigida disfarçadamente nem usada como aprovação. A entrega foi autorizada com base nos defeitos controlados e continua sendo uma **versão para teste funcional pelo usuário**, não homologação de reprodução física ou receita de anúncios.
