#!/usr/bin/env python3
"""Release gate for the narrowly scoped delta over the user-approved APK."""
import json, os
from pathlib import Path
w=Path('.cache/episode-vast');out=w/'release'
r=json.loads((out/'preservation.json').read_text());cases=json.loads((out/'episode-cases.json').read_text())
counts={'episode-tests.txt':24,'vip-tests.txt':9,'movie-live-vast-tests.txt':4,'admob-live-return-tests.txt':18}
for file,count in counts.items():
 s=(out/file).read_text();assert 'Ran %d tests'%count in s and '\nOK' in s and 'skipped' not in s,file
assert set(cases)=={'series','animes','desenhos','doramas','novelas'}
for case in cases.values():
 assert case['request_count']==1 and case['ad_native_started'] and case['ad_native_ended'] and case['ad_release_before_content'] and case['correct_item'] and case['content_playing'] and not case['duplicate_request'] and not case['physical_test']
assert 'AssertionError: unexpectedly None' in (out/'baseline-bypass-reproduction.txt').read_text()
assert r['base_sha256']=='7437ac4da57f682b888fc2fd57393bc1a4ca4ff9a88a18dbf8b0b50e744dddab'
assert r['same_file_inventory_no_added_addon'] and r['all_other_addons_wizard_and_categories_identical'] and not r['added'] and not r['removed']
commit=os.environ['GITHUB_SHA'];tag=os.environ['TAG'];run=os.environ['GITHUB_RUN_ID'];total=sum(counts.values())
url=f'https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/'
text=f'''# SMARTEDTV — base funcional anterior + VAST nos episódios

## Base física usada (não é a release rejeitada)
APK original da release **smartedtv-live-admob-dismiss-final-2**, SHA-256 `{r['base_sha256']}`, anterior a `smartedtv-vast-episodios-1`. O CI baixa esse APK, verifica seu SHA e aplica somente o delta descrito abaixo. Não reconstrói o aplicativo nem usa o APK com os erros relatados como entrada.

## Download e instalação
- [APK universal direto]({url}SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit: `{commit}`
- CI: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Publicação normal/definitiva (não prerelease); não significa homologação física.
- Pacote `smartedtv.full`, certificado, versionName/versionCode e ABIs ARMv7/ARM64 preservados. Instalar por cima, sem desinstalar nem limpar dados/perfil.

## Escopo e diferenças em relação à integração descartada
A integração anterior com `import episode_vast` no monitor e anotação no `handoff` foi descartada. O arquivo `episode_vast.py` não é incluído neste APK. O `handoff` de resolução e seu `_attempt` são idênticos aos da base funcional; nenhum getter de ListItem, consulta de dispositivo ou chamada a helper foi acrescentado neles.

Somente dois arquivos existentes recebem alterações:
'''+''.join('- `'+p+'`\n' for p in r['changed'])+f'''
1. `smart_ads.py`: recuperação de acionamento limitada ao ramo VAST e aos episódios de Séries, Animes, Desenhos, Doramas e Novelas. O helper é incorporado no próprio arquivo já existente: não há novo addon, dependência de importação adicional de addon, SDK ou motor VAST. Exceções na entrada da recuperação não escapam para o monitor original. Todos os nomes globais acrescentados são auditados contra colisões com referências do módulo original.
2. `selection_vast.py`: `begin` registra somente um hash da rota junto à identidade da seleção, protegido por try/except e pelo lock já existente. Isso permite ao monitor reconhecer o episódio que já teve a oportunidade original e não duplicar anúncios. Não consulta classificação nem toca no ListItem. Nenhum URL é gravado nesse marcador. Demais funções, inclusive `handoff`, `_attempt`, `resume_route` e instalação/atualização de provedor, permanecem exatamente iguais à base.

A recuperação aceita somente episódio de rota reconhecida ou procedência explícita de série/categoria, nunca apenas uma extensão de vídeo. Libera o episódio já aberto, chama o **mesmo handoff/motor usado pelos Filmes**, e pede uma vez a reprodução da rota/ListItem selecionados após o retorno. Não cria motor paralelo nem emite complete para simular sucesso. Sem inventário, erro ou término não-completo, o mecanismo original libera o episódio sem complete falso. Retorno automático e reentrada do resolver não são novas seleções; nova seleção manual tem oportunidade normal.

## Preservação obrigatória sobre a base funcional
**{r['preserved_entries']} entradas preservadas; zero arquivos adicionados ou removidos** (desconsiderando a assinatura ZIP, que é refeita e verificada com o mesmo certificado).

Todos os demais addons, arquivos de categorias/Home/navegação, OpenWizard (seus arquivos presentes na base), perfil/manifesto/sementes/pacotes, Brazuca e suas atualizações, XML de addons, manifesto Android, DEX, recursos, bibliotecas, VIP/licenças/checkout, classificação de dispositivo, AdMob/retorno ao canal, motor/tag/tracking VAST, Dropbox e Welcome permanecem byte a byte como no APK anterior. A lista completa de hashes dos arquivos protegidos está em `protected-files.json`.

Nenhum reparo novo de OpenWizard, addon ou categoria foi aplicado. Não se substituem esses componentes por outra versão e não se apagam caches, configurações, addons ou dados do usuário. Um eventual arquivo sem uso que tenha sido extraído da release anterior não é importado pelo novo código; não se mexe no perfil para removê-lo.

## Testes automatizados do APK assinado
**{total} testes controlados aprovados:** 24 de episódios/isolamento, 4 de regressão VAST de Filmes/TV ao vivo, 18 de retorno AdMob e 9 VIP. Código real de handoff/motor com rede e sinais de player/Kodi simulados, sem contato com anúncios/conteúdo de produção.

| Categoria | Solicitação VAST | Sinais de anúncio | Liberação antes do episódio | Item/retorno e início simulado | Duplicação |
|---|---|---|---|---|---|
'''
for category in ('series','animes','desenhos','doramas','novelas'):
 text+=f'| {category} | 1 | AVStarted/Ended | Verificada | Verificado | Não |\n'
text+='''
Também são verificados: ausência de import `episode_vast`, ausência de anotação/getters no ListItem do handoff original, falha na recuperação sem exceção para o monitor, não duplicação de episódio já tratado pelo gate original, nova seleção do mesmo episódio, seleção obsoleta, reentrada automática, GetPath/GetDynPath distintos, headers e item original, no-fill/erro/timeout/skip sem complete falso e preservação do ramo móvel.

## Limites honestos
Não se reproduziu fisicamente o erro OpenWizard/addons relatado pelo usuário e não se atribui uma causa sem logs. A garantia auditada aqui é a origem física na versão anterior e a preservação exata dos componentes fora do VAST listado — não uma declaração de ausência de erros no aparelho.

Não houve instalação no Android nem reprodução física de anúncio/episódio, Filme/TV ao vivo ou AdMob. Os resultados da tabela são controlados, não reprodução real. A confirmação no TV Box continua pendente. Nenhum teste apaga perfil e nenhuma promessa de correção de dados persistidos é feita. A release rejeitada não foi sobrescrita e nada foi enviado ao Dropbox.

## Evidências
'''
for file in ('smart_ads.py.diff','selection_vast.py.diff','protected-files.json','preservation.json','episode-cases.json',*counts,'baseline-bypass-reproduction.txt','signature.txt','badging.txt'):
 text+=f'- [{file}]({url}{file})\n'
(out/'INSTALLATION.md').write_text(text);(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
print('::notice title=Episode VAST delivery identity::'+json.dumps({'commit':commit,'sha256':r['apk_sha256'],'base':r['base_functional_release'],'cases':list(cases),'physical_device_tests':False,'tests':total,'added_files':0,'removed_files':0}))
