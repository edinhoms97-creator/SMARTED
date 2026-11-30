#!/usr/bin/env python3
import json,os,sys
from pathlib import Path
folder=Path(sys.argv[1]);r=json.loads((folder/'preservation.json').read_text())
tag=f"smarted-live-callback-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
text=f'''# SMARTED — candidato VAST exclusivamente ao vivo

[Baixar SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)

**Candidato implementado; não anunciar como validado em TV física ou no painel do provedor.**
Base recuperada 46466727859, SHA-256 `93208bdb8d62052da0e312878f11469d98c109a1ee37f4a5937210e90a797a4c`, a partir do código 03dd215. Não reaplica o watchdog-only 46471447379 nem importa patches posteriores.

Alterações APK: `assets/addons/service.smarted.bootstrap/ads_vast.py` (desvio opcional exclusivamente com estado ao_vivo) e novo `vast_live.py`. Observer criado no worker do anúncio e callbacks bombeados no mesmo worker com xbmc.sleep; nenhuma espera nova na mainthread. Vínculo por URL e onAVStarted; comparação de identidade aceita a omissão de query pelo GetDynPath nativo somente quando a query inteira está ausente, sem alterar a URL enviada ao player/tracking; um callback de fim com outro vídeo ainda tocando é ignorado. Complete depende exclusivamente de onPlayBackEnded da sessão vinculada; EOF, tempo ou 75% não aprovam. Complete e retomada uma vez por sessão; confirmação do canal apenas observa a retomada já pedida, dentro do limite original de 20s, sem repetir PlayMedia; troca de conteúdo pelo usuário não é sobrescrita. Erro, timeout original de 45s, proteção de progresso/tela preta e recuperação permanecem limitados. A ausência transitória do player agora usa o limite de travamento já existente para aguardar o callback nativo (somente live), pois o player pode desmontar antes de entregar Ended.

VOD continua executando o código original; verificação AST reverte somente o desvio live e exige igualdade integral com a base. Original reproduzir, restaurar, parser e sender de tracking intocados. smart_ads.py, ao_vivo.py, URLs/Wrapper/InLine/macros/frequência, AdMob, player nativo/DEX, UI/skin/Manifest e recursos byte a byte preservados. {r['preserved_entries']} entradas idênticas; inventário em all-entries.json.

Testes controlados: 3 ciclos live, complete único após callback modelado, retomada única, callback estranho, EOF sem complete, erro/stop/timeout, conteúdo substituído, concorrência e VOD antes/depois. São testes modelados, não reprodução física. Execução nativa é tentativa separada CI com fixture local; ver native-lab-status.json/artefatos. Sua falha ou indisponibilidade não é omitida e não é aprovação. Não foram enviados pixels de produção. Não há comprovação do catálogo real/dispositivo/painel do provedor.

Reempacotado/alinhado 16 KB e reassinado com o mesmo certificado da base, verificação v1/v2/v3; ARM32 e ARM64 presentes. Sem recompilar Kodi ou alterar Manifest. Não é necessário desinstalar nem limpar dados.

Commit: `{os.environ['GITHUB_SHA']}`
SHA-256: `{r['apk_sha256']}`
Tamanho: {r['apk_bytes']} bytes.
'''
(folder/'INSTALLATION.md').write_text(text)

status_path=folder/'native-lab-status.json'
if status_path.exists():
    status=json.loads(status_path.read_text())
    lines=['\n## Resultado nativo efetivamente observado\n', '| Ciclo | Resultado |', '|---|---|']
    for cycle in status.get('cycles',[]):
        lines.append('| '+str(cycle.get('cycle'))+' | '+str(cycle.get('receipt',{}).get('motivo','não finalizado'))+' |')
    lines.append('\nNão houve aprovação integral 3/3 live nem 5/5 do ensaio. Dois ciclos live receberam Ended/complete e um atingiu o timeout original; VOD fixture antes travou e depois não finalizou. VOD não foi alterado. Sem TV física ou painel de provedor.')
    if status.get('current_apk_repacked_with_every_application_entry_identical'):
        lines.append('\nA execução nativa foi no run 46529591617, commit 495226a363dcc13b17c60c3263c4fe0a86fdd2fb, APK SHA-256 da8780d10b8ec51b97fff32c55c8ba75dc1a05988517222987a50fc530a91491. A publicação desse run falhou HTTP 403 ao criar a release. Este APK foi reempacotado: TODAS as '+str(status['all_application_entries_identical_count'])+' entradas de aplicação têm hashes idênticos ao binário executado, e o certificado é o mesmo. Não foi alegada nova execução nativa deste contêiner; o SHA do arquivo muda por metadados de empacotamento/assinatura. Prova em native-lab-status.json e all-entries.json.')
    with (folder/'INSTALLATION.md').open('a') as f:f.write('\n'.join(lines)+'\n')
