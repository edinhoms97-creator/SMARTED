# Erro 1.1.1.1 — diagnóstico cirúrgico, sem alteração do aplicativo

## Resultado: falha real observada, obtenção de links ainda não validada

**Não foi entregue um APK corrigido nesta etapa.** A rede disponível conseguiu resolver o domínio, abrir TCP e validar TLS, mas não recebeu resposta HTTP antes do timeout. Não foi demonstrado que uma alteração local no resolvedor restauraria o serviço. Trocar DNS, aumentar arbitrariamente timeouts, substituir domínio ou ignorar certificados não é uma solução comprovada e não foi realizado.

O erro no aparelho do usuário não foi reproduzido com log daquele aparelho/rede; os resultados abaixo pertencem exclusivamente a um runner GitHub. Não demonstram bloqueio de operadora, indisponibilidade global do serviço ou sucesso em rede Wi-Fi/móvel.

## Base e estado registrado

- Registro prévio: [CONTENT_RESOLVER_SCOPE_BASELINE.md](CONTENT_RESOLVER_SCOPE_BASELINE.md).
- HEAD antes das alterações desta etapa: `9036fc1f4d7602d8684650a8ee02e04e2a19b4c3`; árvore limpa.
- Base do aplicativo: **build 45996397116**, restaurado por solicitação do usuário.
- Fonte dessa base: `9436b5ef63fe1e4d569328990c92ab1514ce9b0b`.
- SHA-256 do APK-base: `33efaca604526c01f0762a50d2838cadd5f7474287c870de018f0326d58a5b67`.
- Tamanho: 263.222.581 bytes. Universal ARM32/ARM64.
- O APK foi lido e seu hash conferido novamente ao final: **bytes inalterados**.
- VAST original 1508180 permanece intacto; nenhum anúncio foi consultado.
- Nenhuma operação de escrita foi feita no Dropbox.

## Origem exata da mensagem

Arquivo do addon Brazuca incluído na base:

`assets/smarted/profile/addons/plugin.video.BrazucaPlay.Matrix/default.py`

SHA-256 do arquivo empacotado: `f938c3848f4d95e0a131faf7b22c5263604ec92ec363d86800da2bb6d5df9b42`.

O arquivo é comprimido/ofuscado; as linhas abaixo pertencem ao código decodificado, apenas para inspeção, sem executá-lo nem regravá-lo:

| Função | Linha da mensagem |
|---|---:|
| `overflix_resolver` | 3470 |
| `resolver1_episodes` | 3823 |
| `resolver2_episodes` | 3863 |
| `resolver3_episodes` | 3898 |
| `resolver4_episodes` | 3976 |
| `resolver5_episodes` | 4094 |
| `player_normal` | 4587 e 4601 |

`getMovieData` (linhas 811–947) faz consultas HTTP; `overflix_domain` (3324–3352) descobre o domínio anunciado pela própria fonte; `overflix_resolver` (3354–3473) obtém os dados dos servidores de reprodução. Há também `resolver_api` (1031–1047) e `valide_v2` (2809–2843).

**Defeito de diagnóstico comprovado no código:** `getMovieData` retorna string vazia em `except Exception`, perdendo a distinção entre DNS, conexão, leitura e outras falhas. Funções superiores possuem o texto genérico sobre operadora/WARP. Portanto, a mensagem não identifica a causa técnica.

**Achado estático de TLS, não atribuído como causa desta falha:** a base contém uma repetição após `SSLError` com `verify=False`. Isso não foi executado pelo auditor e não foi usado como solução. Todas as consultas desta etapa usaram verificação de certificado. Corrigir esse ramo isoladamente não demonstra recuperação do acesso que está falhando por timeout HTTP.

Não se alterou `player_normal`, validação, catálogo, anúncios nem qualquer outra função a pretexto de melhorar mensagens.

## Serviço, requisição e fases de rede

Host configurado no addon: **`www.overflix.download`**.

Consulta inicial: **`GET https://www.overflix.download/`**. Ela antecede a descoberta do catálogo/domínio e a seleção do servidor. O transporte original usa timeout `(5, 10)` para conexão/leitura.

Em investigações anteriores, a própria fonte redirecionava para `www.overflix.living`, e fornecia os metadados pelo caminho `/index.php?app=videobox&module=video&controller=view&do=playerData&id=<id>`, com cabeçalhos AJAX/Referer. Nesta rodada, esse endpoint **não foi alcançado/validado**, pois a consulta inicial já não respondeu. `www.overflix.living` foi consultado somente como comparação do redirecionamento conhecido; não foi escolhido como substituto ou gravado no aplicativo.

### Teste somente com DNS nativo, sem proxy e com TLS verificado

[Run 46323479176](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46323479176), fonte do auditor `88132ee59de260f6acf08ed6066d6ac7253213bf`.

| Etapa | `www.overflix.download` | `www.overflix.living` — comparação |
|---|---|---|
| DNS nativo | Sucesso, 0,037 s | Sucesso, 0,001 s |
| TCP 443 | Sucesso, 0,006 s | Sucesso, 0,007 s |
| TLS com validação do certificado e SNI | TLS 1.3, 0,025 s | TLS 1.3, 0,026 s |
| Primeiros bytes HTTP depois de TLS | Timeout em 10,010 s | Timeout em 10,010 s |
| GET separado com Requests, TLS verificado | `ReadTimeout` | `ReadTimeout` |
| Código HTTP / redirecionamento atual | Não recebido | Não recebido |

Os tempos são observações do runner, não estimativas do celular. O GET separado teve orçamento `(6, 15)`; o tempo total pode incluir resolução, múltiplos endereços e etapas internas e não equivale a um limite total de 15 segundos.

**Conclusão limitada e comprovada:** nesta rede, DNS, TCP e certificado TLS não explicam a falha observada; a espera de resposta HTTP excedeu o prazo. Não foi possível distinguir silêncio do serviço de filtragem no caminho/WAF ou restrição específica ao runner. Não há comprovação para acusar operadora, trocar endpoint ou contornar uma restrição de terceiros.

## Testes efetivamente executados

- Inspeção estática do addon exato, sem importá-lo ou executar seus serviços.
- DNS nativo dos dois hosts.
- TCP, handshake TLS verificado e primeiros bytes HTTP separados.
- GET HTTPS separado com redirecionamentos padrão e certificado validado, sem proxy de ambiente.
- Hash do APK antes/depois da inspeção: igual.
- `python3 -m py_compile tools/diagnose_content_endpoint.py`: aprovado.
- `npm run verify`: aprovado, como regressão do repositório. Testes antigos de transporte/DNS contidos nessa suíte **não aprovam a abordagem cancelada nem representam execução física**.

| Ambiente/cenário solicitado | Estado |
|---|---|
| Wi-Fi físico | Não disponível; não executado |
| Segunda rede independente | Não disponível; não executado |
| Rede móvel | Não disponível; não executado |
| Android TV/TV Box físico | Não disponível; não executado |
| Obtenção atual de link de filme/episódio | Não validada; bloqueada pela resposta HTTP inicial ausente |
| URL final de mídia e redirecionamentos atuais | Não validados; não alcançados |
| Erro deixou de ocorrer no aparelho | Não demonstrado |

O check verde indica que **a coleta diagnóstica terminou**, não que a reprodução ou a obtenção dos links foi aprovada.

## Alterações e comparação

A tentativa anterior de DNS alternativo/entrega via bootstrap foi cancelada; a release `smarted-content-46323247734-1` foi marcada NÃO INSTALAR. O run terminou `cancelled`. A outra tentativa sem aprovação, `46322715803`, não publicou APK. Nenhuma dessas versões é recomendada.

O commit `88132ee` reverteu as mudanças anteriores da tentativa nos scripts de patch/validação e na configuração de build. Em relação ao estado `549ed50` (após restauração do APK e antes da tentativa de corrigir links), restam somente:

- `tools/diagnose_content_endpoint.py`: auditor somente-leitura, sem DNS alternativo, VPN ou proxy;
- `.github/workflows/build-universal-apk.yml`: apenas o job de inspeção recebe a base restaurada e executa esse auditor, com `contents: read`; não constrói, assina ou publica APK;
- documentação e evidências desta investigação.

**Diferença de código do aplicativo em relação ao início da tarefa: nenhuma.** Nenhum arquivo em `android-build/`, player, anúncios, skin, Manifest, bootstrap, VIP, Cakto, catálogo ou navegação foi alterado por esta etapa. Os scripts `patch_content_links.py` e `validate_content_links.py` foram restaurados ao conteúdo anterior à tentativa; sua existência histórica não significa uso ou inclusão no APK.

## Entrega e bloqueio restante

- Commit de diagnóstico: `88132ee59de260f6acf08ed6066d6ac7253213bf`.
- [Evidência estruturada](evidence/content-resolver-surgical/native-resolver-audit.json).
- **Novo APK: não gerado/entregue**, porque não existe correção de acesso comprovada sob o escopo atual.

O próximo dado necessário é um trecho do `kodi.log` no momento da falha em uma rede real suportada, com URLs assinadas, tokens, cookies e dados pessoais removidos, ou confirmação do responsável pela fonte sobre a disponibilidade e o endpoint autorizado. Sem esse dado, uma troca de serviço/DNS ou um APK declarado corrigido seria especulação ou contorno não autorizado.
