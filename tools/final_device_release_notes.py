#!/usr/bin/env python3
"""Release identity only after exact signed-byte audits and controlled gates."""
import json,os,re
from pathlib import Path
w=Path('.cache/device-final');out=w/'release'
r=json.loads((out/'preservation.json').read_text());n=json.loads((out/'native-preservation.json').read_text())
badging=(out/'badging.txt').read_text();pkg=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging)
assert pkg and pkg[1]=='smartedtv.full' and 'armeabi-v7a' in badging and 'arm64-v8a' in badging
assert 'ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84' in (out/'signature.txt').read_text()
for filename,count in [('controlled-tests.txt',8),('device-mapping-tests.txt',3),('vip-tests.txt',9),('runtime-tests.txt',10),('playback-tests.txt',4),('vast-regressions.txt',16)]:
    text=(out/filename).read_text()
    assert 'Ran %d tests'%count in text and '\nOK' in text and 'skipped' not in text,filename
assert 'PASS 17 controlled native policy cases' in (out/'native-policy-tests.txt').read_text()
commit=os.environ['GITHUB_SHA'];run=os.environ['GITHUB_RUN_ID'];tag=os.environ['TAG']
text=f'''# SMARTEDTV — anúncios por dispositivo, VIP e higiene de execução

## APK e identidade
- [SMARTEDTV-universal.apk](https://github.com/edinhoms97-creator/SMARTED/releases/download/{tag}/SMARTEDTV-universal.apk)
- SHA-256: `{r['apk_sha256']}`
- Commit fonte: `{commit}`
- Build/auditoria: https://github.com/edinhoms97-creator/SMARTED/actions/runs/{run}
- Pacote `{pkg[1]}`, versão `{pkg[3]}` / `{pkg[2]}`, ARMv7 + ARM64 e certificado original preservados.
- Base funcional confirmada pelo usuário: `smarted-home-brazuca-46789951795-1`, SHA `{r['base_sha256']}`.

## Mudanças no APK
1. Classificador Android/Kodi: hardware/ROM/feature TV precedem rótulo genérico Tablet. Celular/tablet convencional: AdMob exclusivo; TV/box/stick/projetor: VAST exclusivo. Decisão fixa na sessão, sem fallback entre redes. MobileAdsInitProvider permanece desativado; guardas nativas precedem SDK init/load. IDs AdMob e tag VAST existentes não mudam.
2. Busy: condição visual instantânea nas três skins, restrita ao escopo do observer VAST existente. Restauração em finally, sem alterar engine/tracking/player/macros.
3. VIP: reutilizado `vip.py` e seu `vip.json` originais, sem novo validador/endpoint/checkout. Guardas adicionais nos disparos Python, init/load nativos e imediatamente antes do show nos callbacks atrasados. Esperas/download/play do VAST reconsultam a licença e liberam o conteúdo selecionado. Sucesso da validação fecha automaticamente a entrada pelo caminho Home existente, sem reinício nem OK extra. Android prioriza `expira_em` exato, com compatibilidade `expira` antiga. A validação remota e persistência Python permanecem byte a byte iguais à base.
4. Execução: wrapper do serviço mantém vivos os workers do boot lento até abort do Kodi; lock impede bootstrap duplicado. Marcador limitado registra saída controlada ou encerramento não observado; não confunde force-stop/reboot com crash confirmado. Limpeza de candidatos conhecidos em `special://temp/archive_cache`: apenas nomes nativos FileItemList .fi, arquivos regulares sem links, vazios há pelo menos 5 minutos ou com pelo menos 7 dias. Até 512 entradas/150 ms por passagem, sem recursão nem varredura do perfil. Limpa no boot e no abort controlado; cache recente é preservado para evitar recargas desnecessárias. Nenhum downloader é chamado pela rotina.

### Arquivos alterados dentro do APK
'''+''.join('- `'+p+'`'+(' (novo)' if p in r['added'] else '')+'\n' for p in r['changed'])+f'''
### Preservação
- Perfil/seed: 2.136 arquivos, zero divergências. Manifesto de seed e providers/migração Brazuca intactos.
- Outros DEX/SDKs, bibliotecas nativas, imagens/fontes, categorias, Favoritos, checkout/QR e engine/tracking VAST mantidos.
- DEX assinado redecodificado: todas as instruções pretendidas conferidas; {n['unrelated_classes_semantically_preserved']} classes e métodos não autorizados preservados semanticamente. Somente sete classes da ponte têm métodos pontualmente alterados; DeviceAdGate é novo.
- Rotina de limpeza NÃO toca VIP (nem seu .tmp), preferências, histórico, favoritos, credenciais, bancos de dados, thumbnails, Brazuca, pacotes/downloads de instalação ou cache/apk Android. Não usa clearApplicationUserData nem rmtree.

## Evidências executadas
- 8 testes de contratos/dispatch/Busy; 3 testes com 17 classificações reais controladas e controles adicionais; 17 casos JVM da política nativa.
- 9 testes VIP com funções reais do APK e backend/Kodi simulados: ativação nas duas redes, Home automática, VOD/Live/categorias, nova leitura de disco, simulação de reinício, expiração/revogação local, inválido negado e callback VAST atrasado. Os guards dos callbacks AdMob são auditados no DEX; SDK real não é executado.
- 10 testes de higiene: 10 ciclos abrir/fechar; reabertura em três processos novos; processo encerrado abruptamente e recuperação; exceção; duplicação; arquivo vazio antigo versus cache recente; limites; links e caminhos inválidos; preservação byte a byte dos sentinelas persistentes.
- 4 testes de playback controlado com engine real e eventos de player simulados: VOD/Live, tracking de conclusão, skip/erro/sem fill e liberação de Busy.
- 16 regressões VAST e testes do contrato de instalação, assinatura/alinhamento/pacote/arquiteturas e auditoria final de arquivos.

## Diagnóstico das falhas e limites
**A causa da mensagem “falhas contínuas” no aparelho do usuário NÃO está confirmada.** A captura e a melhora após limpeza são evidências do sintoma, não stacktrace. Logs antigos do laboratório contêm falha de subprocesso uname em versioncheck; não comprovam crash do processo SMARTEDTV na versão/aparelho relatados. Não foram fornecidos logcat/exit-info/tombstone correlacionados ao episódio. O retorno antecipado do serviço com workers daemon é um risco confirmado por inspeção estática e corrigido; não se afirma que causou o alerta Android.

O marcador e a limpeza são prevenção/diagnóstico conservadores, NÃO prova de solução definitiva. Falha antes de Python/Kodi iniciar não pode ser recuperada por esse serviço. Não houve teste físico de reboot Android, fechamento/reabertura com VOD/Live real, anúncio SDK real, pixel da engrenagem ou teste do dispositivo afetado. Reinício/reabertura/abrupto acima são simulações de processo/arquivos, não substituem esses testes. Revogação LOCAL (`ativo=false`/remoção da licença) é relida a cada guarda; revogação exclusivamente no servidor depende do mecanismo de sincronização existente, não foi adicionada consulta remota periódica nem comprovada propagação instantânea offline.

Instalar como atualização, sem desinstalar/limpar dados. Nenhuma release anterior é sobrescrita. A versão funcional anterior permanece disponível. Para confirmar resolução do crash, coletar logcat crash, dumpsys activity exit-info e kodi.log da ocorrência real, preservando-os antes de qualquer limpeza. Não foi declarada aprovação física.
'''
(out/'INSTALLATION.md').write_text(text)
(out/'SOURCE_COMMIT.txt').write_text(commit+'\n')
for name in ('RUNTIME_STABILITY.md','FINAL_DEVICE_MAPPING_17.md'):
    (out/name).write_bytes((Path('docs')/name).read_bytes())
for file in w.glob('*.diff'):(out/file.name).write_bytes(file.read_bytes())
print('::notice title=Final universal APK identity::'+json.dumps({'sha256':r['apk_sha256'],'commit':commit,'changed':r['changed'],'physical_tests':False}))
