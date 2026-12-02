#!/usr/bin/env python3
"""Publish only after signed-byte audit and explicit controlled regression gates."""
import json,os
from pathlib import Path
w=Path('.cache/episode-vast');out=w/'release'
r=json.loads((out/'preservation.json').read_text());cases=json.loads((out/'episode-cases.json').read_text())
for file,count in [('episode-tests.txt',19),('vip-tests.txt',9),('movie-live-vast-tests.txt',4),('admob-live-return-tests.txt',18)]:
 s=(out/file).read_text();assert 'Ran %d tests'%count in s and '\nOK' in s and 'skipped' not in s,file
assert set(cases)=={'series','animes','desenhos','doramas','novelas'}
for case in cases.values():
 assert case['request_count']==1 and case['ad_native_started'] and case['ad_native_ended'] and case['ad_release_before_content'] and case['correct_item'] and case['content_playing'] and not case['duplicate_request'] and not case['physical_test']
assert 'AssertionError: unexpectedly None' in (out/'baseline-bypass-reproduction.txt').read_text()
commit=os.environ['GITHUB_SHA'];tag=os.environ['TAG'];run=os.environ['GITHUB_RUN_ID']
url=f'https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/'
text=f'''# SMARTEDTV — VAST somente nos episódios das cinco categorias

Publicada como **release normal/definitiva**, não prerelease, conforme a última autorização do usuário. Isso identifica o tipo da publicação, **não uma homologação física que não foi executada**.

## APK e identidade
- [Download direto]({url}SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit exato: `{commit}`
- CI: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Base aprovada: `smartedtv-live-admob-dismiss-final-2`, SHA `{r['base_sha256']}`.
- Mesmo pacote `smartedtv.full`, certificado, versão Android interna e ABIs ARMv7/ARM64; assinaturas v1/v2/v3, zipalign e badging verificados. Esta release tem identificador próprio; não altera o versionCode. Instalar por cima, sem desinstalar nem limpar dados.

## Referência de Filmes e correção pontual
Filmes passam pelo `selection_vast.handoff` e seu `_attempt`: o próprio motor/tag/downloader/player-observer/tracking já aprovado. O código `_attempt` permanece exatamente igual. Não há outro motor, tag, downloader, SDK, contador de frequência ou simulador de conclusão no APK.

O monitor anterior retornava no caminho VAST sem pedir anúncio se uma reprodução não passasse por aquele handoff. O teste de regressão reproduz especificamente esse **callback de episódio sem handoff** na base assinada: zero solicitação/retorno por essa porta. Com a correção, a mesma entrada usa o handoff de Filmes e retorna uma vez. Isso demonstra a lacuna de código; sem log do TV Box não se declara que todas as ausências observadas no aparelho tinham necessariamente essa causa, em vez de no-fill/rede.

A nova recuperação só aceita episódios identificados por rotas originais do resolver, ou conteúdo com procedência explícita de série/categoria; não usa extensão `.m3u8` ou `.mp4` como prova. Séries, Animes, Desenhos, Doramas e Novelas são cobertos, inclusive os resolvers de episódios compartilhados e links diretos com metadados de categoria/série. Não intervém em URL desconhecida ou outro addon.

Se o handoff original já tentou o anúncio, um pequeno marcador no ListItem evita a segunda tentativa no monitor (inclusive no-fill/erro). O marcador só é aplicado no caminho VAST e para episódios. Filmes e canais usam seus argumentos/fluxo anteriores. No celular/tablet, a anotação é no-op e o monitor AdMob continua pelo ramo anterior.

Se o episódio contornou o handoff, o monitor captura sua rota e ListItem completos com o helper capture existente, libera o player, e chama o MESMO handoff de Filmes em worker. A seleção usa o UUID e lock existentes; um callback atrasado não pode tomar a identidade de uma seleção mais nova. O `_attempt` existente carrega/reproduz/libera o anúncio e devolve o controle ao único pedido de reprodução do episódio original, com suas propriedades e opções. A re-resolução usa `selection_vast.resume_route` já existente. Não há seek novo nem alteração dos resolvers.

Sem inventário, erro, skip ou timeout: o motor conserva seu terminal real e libera o episódio sem inventar complete. Nenhuma callback de retorno cria nova oportunidade. Nova seleção manual (inclusive outro episódio) volta ao fluxo normal.

## Arquivos efetivamente alterados no APK
'''+''.join('- `'+p+'`\n' for p in r['changed'])+f'''
- `smart_ads.py`: somente um desvio no ramo VAST de `_talvez_mostrar`, limitado aos episódios.
- `selection_vast.py`: somente anotação do ListItem de episódio antes do native handoff. A consulta de dispositivo ocorre fora do lock de identidade não reentrante; o check/native call atômicos originais permanecem.
- `episode_vast.py`: helper de identificação/orquestração da recuperação de handoff; nenhum motor/SDK/tracking novo.

**{r['preserved_entries']} entradas inalteradas; nenhuma removida.** Todos os DEX, manifesto, recursos/libs, sementes e manifesto de perfil, Brazuca e seus pacotes/atualizações/migração, Home/categorias/Favoritos/navegação, VIP/checkout, classificação, configuração AdMob, retorno AdMob, motor/tracking VAST, Dropbox/Welcome e demais arquivos não listados permanecem byte a byte intactos. As funções `_attempt` e demais funções não autorizadas dos dois módulos tocados são verificadas por AST/segmento exato.

## Testes executados no APK assinado
**50 testes controlados:** 19 de episódios, 4 regressões VAST de Filmes/TV ao vivo, 18 de retorno AdMob e 9 VIP. São testes de código real com rede/Kodi/player/callbacks controlados, sem anúncios ou pixels de produção.

| Categoria | Solicitação | Ad AVStarted/Ended | Liberação antes do episódio | Item correto e reprodução simulada | Sem anúncio duplicado |
|---|---|---|---|---|---|
'''
for category in ('series','animes','desenhos','doramas','novelas'):
 text+=f'| {category} | 1 | Passou | Passou | Passou | Passou |\n'
text+='''
Animes usam uma rota de episódio de JoJo como fixture, não uma consulta ao conteúdo real do provedor. Os casos verificam headers/ListItem, cinco categorias separadas, troca manual, retorno automático/reentrada plugin, chamada já coberta sem duplicação, callback de anúncio não confundido com episódio, Kodi GetPath/GetDynPath distintos, seleção obsoleta, ativação VIP durante espera, no-fill/erro/timeout/skip sem complete falso e exclusão do caminho móvel. Há regressão para evitar consulta de dispositivo sob o lock de seleção.

## Limites explícitos
**Não foram executados em aparelho:** toque e reprodução de anúncio VAST real, vídeo real de cada uma das cinco categorias, Filme/TV real e AdMob real. Portanto os testes não são apresentados como reprodução física efetiva nem aprovação definitiva de compatibilidade com seu TV Box. O limite não foi removido por publicar uma release definitiva. O código e os gates automatizados estão aprovados; a confirmação em aparelho continua necessária. Nenhuma atualização foi enviada ao Dropbox e nenhuma release anterior foi sobrescrita.

## Evidências e diffs completos
'''
for file in ('smart_ads.py.diff','selection_vast.py.diff','episode_vast.py.diff','episode-cases.json','episode-tests.txt','baseline-bypass-reproduction.txt','movie-live-vast-tests.txt','admob-live-return-tests.txt','vip-tests.txt','preservation.json','signature.txt','badging.txt'):
 text+=f'- [{file}]({url}{file})\n'
(out/'INSTALLATION.md').write_text(text);(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
print('::notice title=Episode VAST delivery identity::'+json.dumps({'commit':commit,'sha256':r['apk_sha256'],'cases':list(cases),'physical_device_tests':False,'tests':50}))
