# SMARTEDTV — investigação de falhas, VIP e recuperação segura

## O que foi possível confirmar

O usuário relatou o diálogo Android “O app SMARTEDTV apresenta falhas contínuas”, temporariamente resolvido pela limpeza manual de cache. **Não há nesta sessão logcat/exit-info/tombstone do aparelho correlacionado ao episódio. Não é possível confirmar a causa nem prometer correção definitiva desse crash com esses dados.** Não foi disponibilizada a captura como arquivo nesta etapa; o texto do relato é a evidência do sintoma.

Foram procurados sinais FATAL EXCEPTION, Fatal signal, SIGSEGV, ANR e processo encerrado nos logs disponíveis em `.cache`. Os logs de laboratório antigos (`vast-stability/android-second-monitor.txt`, `android-monitor-diagnostics.log`) mostram exceção Python em `service.xbmc.versioncheck` ao executar subprocesso `uname -rs` (filho sinalizado SIGSEGV). Isso não é evidência de que o processo SMARTEDTV do usuário sofreu a mesma falha, nem identifica corrupção do cache na base atual. Não foi removido esse componente por suposição.

A inspeção da base funcional hash-pinned confirmou que `service.smarted.bootstrap/service.py:main` retorna em ramos de boot lento logo depois de iniciar workers daemon. Não havia `finally` de encerramento/diagnóstico para esses retornos. Isso deixa a vida útil do interpretador/observers dependente de threads auxiliares e é um risco de encerramento inconsistente **identificado no código, não causa comprovada do alerta Android**. O wrapper mantém o serviço até `Monitor.abortRequested()` e registra encerramento. Não mata processos nem reinicia o app.

## Limpeza: escopo fechado e justificativa

Implementação: `android-build/device-final/runtime_hygiene.py`, incorporado como módulo do bootstrap existente. Não é um novo serviço Android, timer recorrente ou downloader.

- Diretório exclusivamente elegível: `special://temp/archive_cache`, traduzido pelo Kodi.
- Somente nomes documentados por Kodi Omega `CFileItemList::GetDiscFileCache` em [xbmc/FileItem.cpp](https://github.com/xbmc/xbmc/blob/Omega/xbmc/FileItem.cpp): CRC hexadecimal de oito caracteres, prefixos opcionais r/mdb/vdb/sp ou windowID e sufixo `.fi`.
- São serializações reconstruíveis de listagens, **não os bancos de vídeo/música**, mesmo quando o nome começa com vdb/mdb.
- Remove apenas arquivos regulares com um único hardlink, vazios há pelo menos 5 minutos ou com idade de pelo menos 7 dias. Cache recente não vazio é mantido para evitar recarga repetida de catálogo. Arquivos vazios recentes podem estar em gravação e também são mantidos.
- Sem recursão, sem glob de todo `.tmp`, sem remover diretórios. Nomes desconhecidos, arquivos protegidos e logs são mantidos. Até 512 entradas ou orçamento de 150 ms entre operações por passagem. Isso limita o trabalho, mas não garante prazo absoluto em armazenamento travado: uma operação de filesystem pode bloquear no kernel.
- Boot: varredura conservadora e marcador running; se o marcador anterior ficou running, registra encerramento não observado. Force-stop, reboot, falha do serviço e crash não são confundidos com diagnóstico definitivo.
- Encerramento: somente após abort controlado do Kodi. Executa a mesma limpeza limitada e marca clean. Em exceção inesperada conserva marcador para recuperação na próxima abertura; SIGKILL não depende de finally.
- Marcador/lock são criados somente em `special://profile/smarted-runtime`; JSON é substituído atomicamente, com log resumido sem URL/código/credenciais. Lock via flock nunca é apagado: não há criação de segundo inode de lock durante execução concorrente.
- Symlinks em qualquer componente são rejeitados, assim como hardlinks nos candidatos; exclusão via dir_fd, sem seguir links. Caminho não traduzido, ausência, filesystem sem suporte ou permissão negada significa skip, nunca ampliar escopo. Em armazenamento Android com alias/symlink não seguro, a limpeza é ignorada e o app continua.
- Não são removidos locks/sessões em uso, cache/apk do Android (pode conter assets extraídos), diretórios de addons, downloads, seed, thumbnails, bancos, logs ou arquivos do Brazuca. O mecanismo existente de seed/migração não foi alterado.

**VIP, inclusive vip.json.tmp, cookies, validade, configurações, favoritos, histórico, perfil, bancos, credenciais e arquivos de instalação estão fora da rotina.** Não usa clearApplicationUserData, limpeza geral da pasta de dados nem rmtree.

Não foi adotado apagar todo cache a cada abertura: isso mascararia a causa, poderia remover arquivos em uso e forçaria downloads/listagens desnecessários. A limpeza não corrige corrupção de DB, biblioteca, APK ou crash antes do serviço iniciar.

## VIP integrado sem sistema duplicado

A fonte de verdade continua sendo `vip.py`/`vip.json` existente. Sem alterar protocolo de validação, geração de códigos, checkout/QR ou persistência Python:

- Reconsulta VIP nos disparos Python e nos checks do fluxo VAST antes/depois de baixar, esperar e tocar; ativação durante uma oportunidade pendente libera o conteúdo atual sem anúncio.
- Guardas nativas antes de SDK init, load e show dos callbacks já carregados.
- `Licenca.ativa` passa a preferir o instante `expira_em`, com fallback ao dia `expira` para formatos antigos. Não estende benefício até fim do dia quando a hora já venceu.
- Sucesso usa `_sair` existente para Home automaticamente, sem OK extra e sem reiniciar app. Tentativa antiga continua sem permissão para fechar tentativa nova.
- Licença é relida de disco, não cacheada por categoria/sessão. Expiração e revogação local retornam à rota de anúncios por dispositivo. Não foi inventada sincronização de revogação no servidor: revogação remota sem sinal local continua dependendo do backend existente. Offline não há como comprovar revogação instantânea.

## Testes e limites

`python3 tools/test_runtime_hygiene.py`: 10 testes controlados de filesystem/processo, incluindo 10 ciclos normais, três processos novos, `os._exit(9)` com recuperação, exceção, lock concorrente, symlinks/hardlinks, nomes desconhecidos, limites, cache recente e arquivos protegidos comparados byte a byte. Retorno antecipado é mantido vivo até abort simulado. Não são testes de reboot Android.

`python3 tools/test_vip_stability.py`: 9 testes com funções reais, backend e Kodi simulados. Ativação nas duas redes, Home automática, categorias/VOD/Live sem disparos, nova leitura de licença em disco, simulação de reboot, expiração e revogação local, código inválido e callbacks VAST atrasados. Os guards AdMob são auditados no DEX; não se executa SDK real.

`python3 tools/test_final_device_playback.py`: 4 testes de engine VAST original com callbacks/media controlados (VOD/Live, tracking/conclusão, erro/skip/no-fill, Busy e ativação VIP durante download pendente). Não são reprodução/fechamento físicos.

A pipeline repete esses testes nos bytes do APK assinado e confere todas as classes/métodos não autorizados, seed de 2.136 arquivos, SDKs, engine, providers, bibliotecas, assinatura, pacote e ABIs.

**Pendente para confirmar resolução no aparelho:** ciclos normais com Kodi real; reboot Android; force-stop e reabertura reais; VOD/Live seguido de fechar/reabrir; Home/Brazuca/Favoritos/VIP e anúncios no dispositivo afetado; correlação de PID/horário entre logcat, exit-info e kodi.log. Nenhum desses itens é declarado aprovado por um mock.

## Coleta não destrutiva se o alerta reaparecer

Com ADB já autorizado, executar `python3 tools/collect_runtime_crash.py --output <diretorio-local>` logo após a ocorrência e antes de limpar cache. O coletor somente lê versão/ABI, logcat crash/main e exit-info do pacote e tenta copiar kodi.log/marcador do armazenamento externo do próprio app. Não executa force-stop, reboot, limpeza, instala APK ou lê VIP/credenciais. Alguns Androids recusam acesso sem permissões; isso fica registrado, sem tentar contornar. Logs completos podem conter dados sensíveis: revisar/redigir antes de compartilhar; não publicar automaticamente.
