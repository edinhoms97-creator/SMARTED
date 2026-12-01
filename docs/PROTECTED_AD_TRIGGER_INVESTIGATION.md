# Investigação do acionamento — candidato protegido cd79319 + ao_vivo

## Estado e critérios

**Resultado parcial: investigação bloqueada antes da reprodução. Causa do relato físico NÃO comprovada. Nenhum patch de aplicativo proposto/aplicado e nenhum APK novo gerado.**

Relato recebido: primeiro acesso a Filmes apresentou anúncio; entrada em TV ao vivo e volta a Filmes não apresentaram outro. Esse relato é evidência fornecida pelo usuário, não um log capturado pelo laboratório. Não se presume impressão ou complete confirmado pelo provedor só porque o anúncio foi visto.

Entrada imutável: release `smarted-external-vigia-46691361022-1`, APK SHA-256 `1757ac89d663b5e51fe16fcfa3cb1e06d14f82cabb32cb96ed021e8c18e59414`; candidato gerado com as ferramentas do commit `d2e11f12d2d15c5b1e8748146c0973813de345a7`. A correção de `ao_vivo.py` está nele, SHA-256 `843feb2be24ec805da29f370346f5a7d46f37e22bdb638904f26fb03a2518c28`.

A etapa inicial do laboratório baixa esse mesmo binário, valida seu SHA e os sete módulos protegidos contra `preservation.json`. Não recompila, não reassina e não transplanta fontes. Não altera módulos nem globals do motor, não limpa regras/profile, não força elegibilidade e não introduz chamada paralela ao VAST.

## Método Android

Ferramentas de laboratório novas: `android_protected_trigger_diagnostic.py` e workflow `investigate-protected-ad-trigger.yml`, chamados por `vast_function_lab=protected-trigger-investigate`. O host reutiliza a preparação de emulador existente; o único novo hook em `android_validation_environment.py` é opt-in para esse diagnóstico. Não está no aplicativo.

- Android API 30 x86_64 com a compatibilidade nativa fornecida pelo próprio ambiente/APK; sem troca de ABI do aplicativo.
- Serviço original permanece em execução. Nenhum addon diagnóstico é injetado, nenhum observador substitui o monitor e nenhum callback sintético é disparado.
- API JSON-RPC **já existente** do Kodi, encaminhada por ADB: observa GUI/player e enumera rotas originais do catálogo. Não habilita servidor por alteração de guisettings.
- Seleção grátis original: foco/label original ou geometria do controle lida do XML exato do candidato. O fallback só toca quando os dois cartões de QR estão visíveis e exige o log original do callback. Não seleciona compra, VIP ou checkout.
- `Player.Open`, se alcançado, recebe a rota original de um item real enumerado no catálogo. É seleção de conteúdo via API nativa, não chamada direta/forçada à função de anúncio e não equivale a um toque físico no menu Filmes.
- Captura integral de `kodi.log`, `logcat`, screenshots, leitura de `ads-regra.json` e snapshots JSON-RPC antes/depois. Logs e catálogo completos ficam no artefato de acesso controlado: podem conter URLs/credenciais de mídia e não são copiados indiscriminadamente para o Git.
- Não há MITM, certificado extra, substituição da tag, monkeypatch de downloader, proxy alternativo ou desativação de TLS. Assim, corpos HTTPS e flags privadas não expostos pelos logs originais ficam **desconhecidos**, não são inventados.

## Tentativa Android 1 — executada

[Run 46697811516](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46697811516), ferramentas `f2a4a14`; diagnóstico de leitura posterior [46699256500](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46699256500).

Resultados observados:

1. SHA integral e sete módulos conferidos; instalação/abertura do Android executadas.
2. `JSONRPC.Ping` respondeu `pong`.
3. GUI retornou janela 13000, label `Sistema`, sem controle focado. Player sem reprodução e labels de conteúdo vazios.
4. Screenshot final mostra a tela original de escolha, com os cartões QR e o botão de anúncios. **Limitação do primeiro driver:** tratou o foco vazio da janela subjacente como impossibilidade de navegação; não selecionou o botão grátis. Não é uma falha de acionamento VAST reproduzida.
5. `Files.GetDirectory` da raiz original Brazuca expirou no prazo de observação de 25 s. Isso é timeout da enumeração JSON-RPC, **não** timeout HTTP da Clickadilla. Catálogo não obtido; nenhum `Player.Open` foi enviado pelo driver.
6. Log original confirma `motor=vast (validacao-clickadilla-1508180-admob-desativado)` e `gancho de intersticial ligado`. Há uma exceção `service.xbmc.versioncheck`/subprocesso `uname -rs` SIGSEGV no emulador; não há evidência que a vincule ao relato do usuário.
7. Todos os casos de reprodução foram registrados individualmente como **não executados**. Solicitação VAST, resposta, inventário, criativo, impressão, complete e conteúdo aberto permanecem desconhecidos.

**Run verde só indica que o diagnóstico terminou e salvou evidências. Não significa reprodução de anúncio aprovada.**

A segunda tentativa corrige somente o driver de laboratório: usa a geometria do XML original e exige confirmação dos callbacks 312/906. Também permite executar itens disponíveis sem exigir antecipadamente cinco em ambos os grupos. O binário permanece idêntico.

## Tentativa Android 2 — executada

[Run 46699589547](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46699589547), ferramentas `41e35e8`. Mesmo APK e mesmos sete hashes. O reconhecimento da tela encontrou as duas regiões QR; o toque ADB no centro do controle 312, calculado do XML exato, retornou código 0. Porém, não houve confirmação pelo log do callback dentro da janela observada. A segunda confirmação (906), enumeração e reprodução não foram executadas. Todos os 32 casos ficaram `not-run`, com motivo `original-free-choice-callback-not-confirmed`.

Isso significa **entrada não comprovada no modo grátis pelo laboratório**, não prova de callback quebrado no aparelho e não prova de flag VAST presa. Toque aceito pelo ADB não é callback executado. A screenshot final ainda mostra a tela inicial.

Conferência adicional somente leitura [46701123501](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46701123501): o `default.py` exato do welcome tem SHA-256 `22d6b4412102f017a1ad36a3c732a9a89444f547b03909f3004831fc7b67e229`; seu `onClick` realmente contém `onClick recebido: control_id=%s` e `Botao 312`. Portanto, o marcador exigido não era uma suposição de versão mais recente. Essa conferência não altera o welcome nem resolve o bloqueio.

### Logs e resultados individuais

- [Artefato integral da tentativa 1](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46697811516/artifacts/15514494746): `protected-trigger-investigation`, ~2,5 MB.
- [Artefato integral da tentativa 2](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46699589547/artifacts/15517515885): mesmo nome, ~1,9 MB.
- Retenção configurada: 14 dias. Contêm logs completos **das tentativas de laboratório**, screenshots e leituras, NÃO logs de um anúncio funcional inexistente nessa execução.
- Evidências compactas duráveis: [tentativa 1 — 32 casos](evidence/protected-trigger/attempt1-report.json), [tentativa 2 — 32 casos](evidence/protected-trigger/attempt2-report.json), [resposta de catálogo](evidence/protected-trigger/attempt1-catalog.json), [contrato exato do welcome](evidence/protected-trigger/exact-welcome-callback-contract.json).
- O JSON separa cada filme/canal/transição/fase. Restart e tentativa após timeout/falha **de anúncio** não foram alcançados; não se conta o timeout JSON-RPC como falha VAST seguida de retry.
- Nenhum anúncio reproduzido/complete validado com inventário real; nenhum VAST local usado. Não se confunde isso com “zero inventário”: a situação do inventário permaneceu desconhecida.
- Os timestamps dos runners/emuladores são mantidos como capturados; não determinam a data local desta sessão.

## Cadeia original e hipóteses verificáveis — leitura, não diagnóstico físico

Caminho existente: evento nativo `onPlayBackStarted` incrementa `sessao`; `onAVStarted` → `MonitorPreRoll._talvez_mostrar` → `mostrar_preroll` → `ads_regra.abrir_troca/pode_anunciar/reservar_tentativa` → `_disparar` → worker `_ciclo_vast` → `abrir_anuncio` → fluxo VAST original. A retomada live usa o wrapper/helper original e não pode ser substituída por uma nova chamada de anúncio na rota do catálogo.

| Ponto original | Pode impedir nova tentativa? | Evidência necessária antes de atribuir causa |
|---|---|---|
| `_em_vast` | Sim: callbacks retornam enquanto verdadeiro | Flag e worker/lock no primeiro ciclo e na seleção posterior; não basta silêncio de log |
| `_vast_lock`/worker | Pode impedir conclusão/liberação | Estado e stack reais; não matar/resetar worker para simular reparo |
| `_ate_ignorar_volta_vast`, `_volta_vast_chave` | Janela de 18 s distingue retorno do mesmo caminho normalizado | Caminho/chave anterior e novo e instante do callback; conteúdo diferente não deveria ser tratado como retorno |
| `Retomada.e_volta` | Reconhece continuação para não duplicar anúncio | Estado capturado e classificação real da segunda seleção |
| `_ultima_sessao` + `_ultimo_caminho_preroll` | Bloqueia mesmo início com mesma chave | Sessão/chave reais, incluindo título e stream normalizado |
| `ads_regra.tentativa/conteudo/anunciado` | Tentativa única no mesmo bilhete, inclusive falha | JSON antes/depois e identidade efetiva da seleção; chaves distintas passam por `abrir_troca` e removem marcas anteriores |
| `ads_regra.INTERVALO` | Valor de código é **0**, apesar dos comentários legados sobre dois minutos | Não existe evidência para culpar intervalo de dois minutos nem autorização para alterar regra |
| Fetch/parser/criativo | Pode falhar mesmo após oportunidade aceita | Requisição e resposta reais; silêncio não é no-fill |

`pre-roll: pedido` é retorno de despacho de worker e **não prova** requisição HTTP, criativo carregado ou impressão. `ads_regra.registrar_anuncio` também pode marcar a tentativa quando o worker foi aceito; esse estado isolado não é recibo do provedor. `concluir_anuncio()` é função de regra/retorno, **não equivale** ao pixel VAST `complete`. O complete original depende de fim nativo confirmado. Esses componentes ficam intactos.

Nenhuma hipótese acima foi elevada a causa comprovada. Se a causa for interna ao motor congelado, será documentada como conflito de escopo, sem contorná-la por escrita externa de flags ou reset das regras.

## Matriz e classificação

A matriz prevê, por fase: cinco filmes distintos, cinco canais distintos, Filme→Canal→Filme e Canal A→B→A; repete após reinício do processo, sem limpar dados. O JSON registra 32 linhas individuais, além da situação de retry após falha. Casos não alcançados são `not-run`, não aprovados.

Para cada caso há campos separados de solicitação, resposta, no-fill, erro HTTP, erro XML, criativo carregado, início, impressão, complete e conteúdo aberto. Sem evidência, usa `unknown-not-observed`; nunca converte solicitação aceita em anúncio reproduzido. VAST local não foi utilizado: não se desviou a tag protegida para uma fixture.

## Gate antes de corrigir/gerar

Ainda faltam: log de um anúncio efetivamente funcional e das aberturas posteriores na mesma sessão; comparação dos estados/identidades; causa comprovada; identificação de arquivo externo afetado e diff justificado. **Não há diff corretivo de aplicativo por enquanto.**

Os hashes completos de referência/candidato estão em [preservation.json](evidence/protected-vast-external/preservation.json) e na [entrega anterior](evidence/protected-vast-external/RESULTADO.md). Como não houve alteração do aplicativo nesta investigação, não há novos hashes pós-correção nem novo APK universal a homologar.

## Hashes conferidos novamente no laboratório

Antes = candidato selecionado; depois = mesmo APK utilizado no laboratório. Igualdade também com os sete módulos do cd79319 original. Todas as linhas abaixo foram verificadas pelo runner antes de instalar; o SHA integral cobre os demais helpers/configurações e a correção de ao_vivo.

| Arquivo | SHA-256 antes = depois |
|---|---|
| `ad_return.py` | `e5e92999e9e200476e55ac9d4a6000fb9ad8afb2afd90a1650d79d52731ed112` |
| `ads_regra.py` | `9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563` |
| `ads_vast.py` | `5dedb2b91543801991254ced38ca40093943961d7ef31e7be350aaceb44dbc2a` |
| `smart_ads.py` | `7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36` |
| `ads_admob.py` | `6a5281b10d12487f81f18045836506e6fe1851565d4cedf1baed5019f989a05a` |
| `vast_live.py` | `22aed0a4147f53732c8c98c4f116d77c35b55644c5fff4e1fa695092c4f6c9f2` |
| `live_return.py` | `a6f2e38ee0c08d0bd7c16f56f6a342e18c7a96966575b8082318fd3920cc62ec` |

## Mudanças do repositório e testes de ferramentas

Somente ferramentas/workflows de diagnóstico e documentação/evidências. Nenhuma alteração em source/payload do aplicativo, no motor, nas regras/helpers ou no watcher já corrigido. Novo código de laboratório: commit `f2a4a14`, leitura redigida/testes `ea4720f`, navegação de modal `41e35e8`, conferência de contrato `80b772c`. O commit do APK de entrada continua `d2e11f1`; commits de laboratório não geraram APK.

- 6 testes unitários do DRIVER: PASS, incluindo não confundir ausência de observação com no-fill/complete e não clicar especulativamente fora da tela original. Não são testes de anúncio.
- 27 testes controlados anteriores do watcher: PASS novamente, sem alteração do watcher.
- 14 contratos estáticos do VAST: PASS novamente.
- `npm run verify`: PASS. Essas suites não substituem a reprodução Android solicitada.

## Evidência necessária para destravar a comparação real

É necessário o `kodi.log` (e `kodi.old.log`, se já houve reinício) do aparelho onde o primeiro anúncio apareceu, cobrindo a mesma sessão **Filme → Canal → Filme**, junto dos nomes/horários aproximados das seleções. Não enviar senhas/tokens em chat: logs podem conter URLs autenticadas; compartilhar como arquivo privado e ocultar credenciais. Se disponível, anexar também `ads-regra.json` do mesmo intervalo e logcat. **Não apagar dados, não reinstalar para zerar estado e não resetar flags/regras para coletar.**

Isso permitirá buscar os motivos originais (`mesmo inicio`, `sem anuncio: ...`, exceções, retorno), confrontar identidade e tentativa persistida e separar falta de acionamento de falha HTTP/XML/criativo. Se o log original não expuser resposta/flags, a lacuna continuará explícita: não se inferirá no-fill nem complete e não se introduzirá um segundo motor para produzir uma aprovação artificial.

**Entrega final de APK fica retida pelo gate solicitado:** não há causa comprovada/diff externo justificável nem ciclos de anúncio+conteúdo aprovados. O APK anterior permanece apenas entrada de investigação, não uma nova correção de acionamento. Nenhum arquivo oficial externo foi sobrescrito e nenhum PR foi mesclado.
