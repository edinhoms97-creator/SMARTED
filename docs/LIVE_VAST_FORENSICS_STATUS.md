# VAST ao vivo — investigação bloqueada; correção não demonstrada

**Estado: NÃO CORRIGIDO. Não foi gerado novo APK.**

A regra de não alterar por suposição foi mantida. A tentativa anterior do vigia não foi repetida, e nenhum callback, prazo de proteção ou código de aplicação foi modificado neste acompanhamento.

## Base

APK 46466727859, com VOD aprovado pelo usuário. SHA-256:

`93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`

A versão rejeitada 46471447379 não foi usada como base para reaplicar a mudança de vigia. Nenhum pacote foi recompilado/reassinado/publicado como solução.

## O que foi investigado além da rotina VAST

A inspeção somente leitura decodificou também as funções de reprodução do addon Brazuca, além do serviço SMARTED, retorno de conteúdo e monitor de anúncios. Inventário com hashes em `evidence/live-vast-forensics/playback-owner-inventory.json`.

- `player_normal` e `playlist` do Brazuca: resolução do canal, entrega ao player, proxy, playlist e `RepeatOne`.
- `MonitorPreRoll`: callbacks de início/AV/stop/end, mutex do ciclo VAST e chamada do vigia de imagem.
- `ads_vast.reproduzir`: observador `_AdEvents`, saídas por `onPlayBackEnded`, `onPlayBackStopped`, erro, ausência de vídeo, tela preta, travamento e prazo máximo.
- `ads_vast.exibir_e_devolver`: solicita `restaurar` depois que `exibir` devolve o recibo.
- `restaurar` e `_smarted_restaurar_original`: reabertura/reconexão e diferença entre retomada de canal sem seek e VOD com seek.
- Rotas AdMob/foco presentes em `smart_ads`, além do retorno VIP (`retomar.continuar`), examinadas sem modificá-las.

**Isso mapeia quem pode controlar/retomar o player, mas NÃO identifica qual saída foi acionada no problema do usuário.** A existência de uma chamada ou uma corrida possível no código não prova que tenha ocorrido no aparelho. Não foi atribuída a causa a `RepeatOne`, proxy, callback atrasado ou outro componente sem registro de execução.

## Laboratório Android e registros reais

O Android 11/API 30 iniciou o APK ARM original por tradução nativa. Isso comprova instalação/abertura, não reprodução de anúncio. Foi preparado um ensaio isolado, com criativo local H.264/AAC de **24,000 segundos**, duração conferida por ffprobe, para cinco ciclos: VOD, três aberturas de TV ao vivo e VOD novamente.

O plano de instrumentação registra callbacks nativos, estado/posição do vídeo, quartis/complete, recibo de saída, chamada de restauração e pilha de quem emite PlayMedia. Ele usa módulos originais extraídos do APK e mídia/VAST locais. NÃO usa anúncios Clickadilla para fabricar impressões. As mudanças de perfil, addon de laboratório e bloqueio preventivo de tráfego são exclusivos do emulador descartável; não fazem parte do APK.

**O ensaio não chegou a executar os ciclos.**

| Execução | Resultado observado |
|---|---|
| [46476411687](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46476411687) | Instalação/abertura OK; API do Kodi recusou desativar o serviço (`-32602`, `Invalid params`). Ensaio interrompido antes de tocar mídia. |
| [46477661054](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46477661054) | Preparação bloqueada: módulo `multiport` indisponível no firewall do emulador. Nenhum ciclo executado. |
| [46478612483](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46478612483) | Regras por porta aplicadas, mídia de 24 s gerada, APK reiniciado. ADB aceitou as teclas, mas o script nativo não iniciou; arquivo de eventos ausente. ADB retornar zero NÃO comprova execução do script. |
| [46481164268](https://github.com/edinhoms97-creator/SMARTED/actions/runs/46481164268) | Tentativa adicional por addon temporário/API nativa: `Addons.GetAddonDetails`, `SetAddonEnabled` e `ExecuteAddon` responderam `Invalid params`; rastreamento não iniciou. |

Trecho do último resultado:

```json
{
  "android_executed": true,
  "install": {"code": 0, "output": "Performing Streamed Install\nSuccess\n"},
  "lab_status": "blocked-native-script-not-launched",
  "rpc_probe": {"result": "pong"},
  "lab_addon_execute": {"error": {"code": -32602, "message": "Invalid params."}},
  "cycles": []
}
```

Os quatro resultados detalhados estão em `evidence/live-vast-forensics/*-attempt.json`. Os artefatos `native-live-vast-forensics` nas execuções preservam logs Android/Kodi. Os workflows de coleta antigos terminaram sem erro do comando principal apesar do bloqueio: **workflow verde não significa ciclos aprovados**. Foi acrescentada uma trava explícita para que futuras execuções falhem quando os ciclos nativos não forem coletados.

## Critérios que continuam pendentes

- **0 de 3 reproduções de TV ao vivo executadas/validadas.**
- Sem sequência observada `start → 50% → 75% → complete → retomada`.
- Sem comprovação nativa de tracking ou ausência de retomada duplicada.
- Sem comparação nativa de VOD antes/depois de uma correção — nenhuma correção foi aplicada.
- Sem evento/callback real identificado como origem do corte no aparelho.
- Sem validação em TV física, canais do usuário ou painel Clickadilla.

O arquivo `evidence/live-vast-forensics/acceptance-status.json` registra esses critérios como não atendidos. Gerar uma mídia e verificar sua duração NÃO equivale a reproduzi-la.

## Preservação e arquivos alterados

**Nenhuma entrada do APK foi alterada.** Portanto não houve alteração no VOD, tracking, URL, Wrapper/InLine, macros, frequência, AdMob, VIP, player nativo, interface, skin ou Manifest. Isso é preservação por ausência de alteração, não comprovação de reprodução antes/depois.

As mudanças do repositório são somente de investigação: `tools/inspect_live_player_owners.py`, `tools/native_live_vast_probe.py`, `tools/native_live_vast_script.py`, hook condicionado por variável de laboratório em `tools/android_validation_environment.py`, job isolado em `.github/workflows/build-universal-apk.yml` e esta documentação/evidência. `npm run verify` e compilação Python passaram; isso também não substitui os ciclos Android pendentes.

Não há link nem SHA de um novo APK corretivo, pois nenhuma correção foi demonstrada. O bloqueio atual é obter um rastreamento nativo válido de uma execução que reproduza o corte. Nenhuma alteração por hipótese foi entregue para contornar essa falta de evidência.
