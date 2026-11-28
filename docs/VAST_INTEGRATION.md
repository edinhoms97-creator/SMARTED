# Integração VAST — ClickAdilla Spot #1508180 (AD Code #474056 SMARTED)

## Endpoint
- **VAST Tag URL**: `https://vast.yomeno.xyz/vast?spot_id=1508180`
- **Formato**: GET request, resposta XML VAST (podem ser InLine direto ou Wrapper/redirect)
- **Protocolo**: HTTPS (TLS 1.2+)
- **Método**: Pre-roll (antes do conteúdo principal)
- **Plataformas**: Android TV (Kodi player nativo) + Mobile (WebView HTML5 player)

## Documentação Oficial
- ClickAdilla In-Stream Ads: https://clickadilla.com/help/advertisers/4640094-in-stream-video-ads
- IAB VAST 4.2: https://iabtechlab.com/wp-content/uploads/2019/06/VAST_4.2_final_june26.pdf
- Formato da tag confirmado: `vast.yomeno.xyz/vast?spot_id=XXXXX` (mesmo domínio usado por outras tags ClickAdilla verificadas)

## Arquivos Modificados (apenas VAST logic)
| Arquivo | Plataforma | Função |
|---|---|---|
| `assets/addons/script.smartedtv.welcome/vast.py` | Kodi/TV | Cliente VAST Python: fetch TLS, wrapper resolution, parse XML, seleção MP4, tracking beacons |
| `assets/addons/script.smartedtv.welcome/vast_player.py` | Kodi/TV | Adapter xbmc.Player: snapshot/restore, callbacks de playback, stall detection |
| `assets/smartedtv/js/vast.js` | Mobile/Web | VastPlayer HTML5: overlay fullscreen, `<video>` com autoplay+mute fallback, skip button, beacons via Image pixel |
| `assets/smartedtv/js/config.js` | Ambas | URL do VAST tag + AdMob desabilitado |

## Arquivos NÃO Modificados (preservados)
- `skin/skin.estilo.personalizado/` — skin original intacta
- `assets/addons/service.smartedtv.startup/` — inicialização
- `assets/smartedtv/index.html`, `app.js`, `services.js`, `css/` — UI web
- `default.py`, `addon.xml` dos addons — telas de entrada

## Fluxo Pre-Roll
```
TV (Kodi):
  Usuário clica "Continuar grátis" → vast_player.run_session()
    → Snapshot do conteúdo atual (URL + posição)
    → vast.play_preroll_or_fallback()  [timeout 10s]
      → fetch_vast(tag_url) [TLS 1.2, UA Chrome Android]
      → Se Wrapper: seguir VASTAdTagURI (até 5 hops)
      → Selecionar MediaFile MP4 progressive (maior resolução, não VPAID)
    → Pausar conteúdo, reproduzir ad com xbmc.Player
    → Fire beacons: impression, start, 25%, 50%, 75%, complete/skip/error
    → Parar ad, restaurar conteúdo no tempo exato (seek confirmado)
    → Qualquer falha → fallback limpo (sem tela preta)

Mobile (WebView):
  Usuário clica "Continuar com anúncios" → Services.ads.startSession()
    → new SmartedtvVast.VastPlayer({tagUrl, timeoutMs})
    → player.play() → overlay fullscreen com <video playsinline>
    → Autoplay: se bloqueado, muta e tenta novamente
    → Beacons via Image() pixel (não depende de CORS preflight)
    → Skip button aparece após skipoffset
    → Ao finalizar/errar: remove overlay, retoma conteúdo
```

## AdMob
- **Desabilitado completamente**: `admob.enabled = false`, IDs zerados
- VAST ClickAdilla é o único provedor ativo em ambas as plataformas
- Arquivo `admob.js` permanece mas nunca é ativado

## Garantias Técnicas
- TLS 1.2+ em todas as requisições HTTPS
- Timeout de 10s para requisição inicial, 8s por wrapper hop
- Stall detection de 12s (se o vídeo travar, cai para fallback)
- Wrappers seguidos até 5 níveis (padrão IAB)
- VPAID/JS filtrados (causariam tela preta no Kodi)
- Beacons em threads daemon (nunca bloqueiam UI)
- Restauração de VOD seek-confirmada (não apenas seekTime cego)
- Nenhuma exceção não-tratada chega ao usuário

## Resultado dos Testes (CI)
| Teste | Resultado |
|---|---|
| T1 — Requisição VAST (HTTPS, XML válido) | ✓ PASSOU |
| T2 — Reprodução (parse, wrapper, MP4 compatível, filtro VPAID) | ✓ PASSOU |
| T3 — Fluxo completo (request→play→tracking→resume→fallback) | ✓ PASSOU |
