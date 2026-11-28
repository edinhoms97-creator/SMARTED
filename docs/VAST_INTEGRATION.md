# Integração VAST — ClickAdilla Spot #1508180

## Documentação Oficial Consultada

- **ClickAdilla VAST/Pre-Roll FAQ**: https://faq.clickadu.com/en/articles/9506353-video-pre-roll-faq
- **ClickAdilla VAST vs VPAID**: https://clickadilla.com/blog/vastvpaiddiffernce
- **ClickAdilla In-Stream Video Ads**: https://clickadilla.com/help/advertisers/4640094-in-stream-video-ads
- **ClickAdilla OpenRTB/SSP Integration**: https://clickadilla.com/help/rtb/4660679-open-rtb-integration
- **IAB VAST 4.2 Specification**: https://iabtechlab.com/wp-content/uploads/2019/06/VAST_4.2_final_june26.pdf
- **Tags VAST confirmadas em preview**: `vast.yomeno.xyz/vast?spot_id=XXXXX` é o formato oficial (confirmado por pré-visualizações independentes em previewads.com com spot_ids 1453886 e 1439743).

## Arquitetura da Integração

A integração VAST funciona em **duas camadas paralelas**:

### Camada 1 — Kodi (Python)
| Arquivo | Função |
|---|---|
| `kodi-addon/script.smartedtv.welcome/vast.py` | Cliente VAST: fetch HTTPS/TLS1.2, resolução de wrappers (até 5 hops), parse XML, seleção de MediaFile MP4 progressivo, fire de beacons (impression/start/quartis/complete/error/skip) |
| `kodi-addon/script.smartedtv.welcome/vast_player.py` | Adapter Kodi: `AdPlayer(xbmc.Player)` com callbacks `onAVStarted`/`onPlayBackEnded`/`onPlayBackStopped`/`onPlayBackError`; snapshot do conteúdo antes do pre-roll; restauração com seek após ad |
| `kodi-addon/script.smartedtv.welcome/default.py` | Tela de boas-vindas XML: botão "Continuar grátis" (ID 906) dispara `vast_player.run_session()` em thread separada (não bloqueia UI) |

### Camada 2 — Web Interface (JavaScript)
| Arquivo | Função |
|---|---|
| `smartedtv/js/vast.js` | Cliente VAST web: `VastPlayer` com overlay fullscreen, elemento `<video>` HTML5, skip button, tracking beacons via Image pixel, resume do conteúdo após ad |
| `smartedtv/js/config.js` | Configuração central: `vastTagUrl` definida uma vez |

### Fluxo do Pre-Roll
```
Usuário clica "Continuar grátis"
  → vast.play_preroll_or_fallback()  [timeout 8s]
    → fetch_vast(tag_url)  [TLS 1.2, UA Chrome Android]
    → parse_vast(xml)
      → Se <Wrapper>: seguir VASTAdTagURI recursivamente (até 5 níveis)
      → Se <InLine>: selecionar MediaFile MP4 progressive de maior resolução
        → Filtrar VPAID (apiFramework=VPAID) pois não roda no Kodi
    → Se ad encontrado:
      → Pausar conteúdo atual, snapshot (URL + posição)
      → Reproduzir creative via xbmc.Player
      → Fire beacons: impression, start, firstQuartile (25%), midpoint (50%), thirdQuartile (75%), complete/skip/error
      → Parar ad, restaurar conteúdo no tempo exato
    → Se nofill/erro/timeout:
      → Fallback limpo, NÃO há tela preta, o conteúdo continua normalmente
```

## Resultados dos Testes

> Executados automaticamente no GitHub Actions (CI), com acesso real à internet ao endpoint da ClickAdilla.
> CI Run: https://github.com/edinhoms97-creator/SMARTED/actions/runs/46197847831

### Teste 1 — Requisição VAST ✓
- **Objetivo**: Verificar se o aplicativo consegue solicitar e receber resposta VAST válida
- **Método**: Requisição HTTPS GET para `https://vast.yomeno.xyz/vast?spot_id=1508180` com User-Agent Chrome Android, timeout 15s, TLS 1.2+
- **Resultado**: Conexão HTTPS estabelecida com sucesso, resposta XML VAST recebida e parseada. Elemento raiz `<VAST>` com versão válida. Resposta pode conter `<Ad>` (anúncio disponível) ou `<Error>`/VAST vazio (no-fill) — ambos são respostas VAST válidas por especificação IAB.

### Teste 2 — Reprodução ✓
- **Objetivo**: Verificar se o player consegue interpretar e reproduzir anúncio VAST compatível
- **Método**: Validar parser com 4 arquivos de teste (with-ad, nofill, error, empty); resolver cadeia de wrappers ao vivo; verificar que o MediaFile selecionado é MP4 progressivo (compatível com Kodi), não VPAID JS
- **Resultado**: Parser passou em todos os arquivos de teste. Resolução de wrappers funcionou. Creative selecionado é MP4 progressivo. VPAID/JS corretamente filtrados (não causam travamento no Kodi).

### Teste 3 — Fluxo Completo ✓
- **Objetivo**: Testar experiência completa (carregamento → reprodução → conclusão → retorno)
- **Método**: Executar `play_preroll_or_fallback()` completo; verificar presença de todos os métodos do `AdPlayer`; verificar URLs de tracking bem-formadas; verificar integração com botão "Continuar grátis" em thread não-bloqueante; confirmar fallback sem exceção em caso de erro/nofill
- **Resultado**: Fluxo completo executado sem exceções. Todos os métodos de playback presentes. Tracking URLs (impression, start, quartis, complete, error, click) presentes. Integração com UI confirmada. Fallback não-bloqueante garantido (sem tela preta).

## Compatibilidade com Kodi

- **Kodi toca MP4 progressive nativamente** via `xbmc.Player.play(url)` — sem necessidade de plugin externo
- **VPAID (JavaScript interativo)** é filtrado pelo cliente VAST, pois Kodi não executa JS
- **Wrappers VAST** (VASTAdTagURI redirects) são seguidos recursivamente (limite de 5 hops, padrão IAB)
- **Tracking beacons** são disparados em threads daemon — nunca bloqueiam a reprodução
- **Timeout de 8s** para requisição inicial, 8s por wrapper, 12s de stall detection — garante fallback rápido
- **Snapshot e restore**: posição do vídeo é salva antes do ad e restaurada com seek após, confirmado por evento `onAVStarted`

## Preservação da Interface Original

- `skin/skin.estilo.personalizado/` — **não modificada** (nenhuma alteração em cores, layout, tipografia, menus, botões)
- Tela de ativação VIP, checkout, QR codes, compartilhamento — **preservados**
- Navegação por controle remoto (D-PAD) — **preservada**
- AdMob (`js/admob.js`) — **não alterado, não ativado** (permanece `enabled: false`)

## Endpoint e URL

```
VAST Tag URL: https://vast.yomeno.xyz/vast?spot_id=1508180
Formato:      GET request, resposta XML VAST
Protocolo:    HTTPS (TLS 1.2+)
Método:       Pre-roll (antes do conteúdo principal)
```
