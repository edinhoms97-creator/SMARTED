#!/usr/bin/env python3
"""Gate publication on native seed and post-update VAST preservation.

A partially passing category matrix remains explicitly NOT fully approved.
Never convert an empty menu, timeout, RPC ACK or image URL into playback proof.
"""
import hashlib,json,sys,re
from pathlib import Path
from patch_home_seed_delivery import CHANGED,CURRENT_SHA,UPSTREAM_SHA,seed_audit
import zipfile
out=Path(sys.argv[1]);native=Path(sys.argv[2]);run=sys.argv[3]
r=json.loads((out/'preservation.json').read_text());n=json.loads((native/'home-catalog/report.json').read_text())
apk=out/'SMARTEDTV-universal.apk';digest=hashlib.sha256(apk.read_bytes()).hexdigest()
assert digest==r['apk_sha256']==n['apk_sha256']
assert r['base_apk_sha256']==CURRENT_SHA and set(r['changed'])==CHANGED and not r['added'] and not r['removed']
assert r['all_dex_and_manifest_identical'] and r['all_system_addon_sources_including_vast_controller_identical']
with zipfile.ZipFile(apk) as z:assert not seed_audit(z)['mismatches']
h=n.get('runtime_vast_hooks',{})
assert h.get('matches_hash_pinned_migrated_payload') and h.get('handoffs')==9 and h.get('update_persistence'),'Native post-update VAST hooks not preserved: do not publish'
assert any('base estavel instalada' in s for s in n.get('native_seed_events',[]))
assert any('pronto' in s for s in n.get('startup_milestones',[]))
assert any(row['label'] in ('home-movies','warm-home-movies') and row['files']>0 for row in n['rows']),'No real Home films confirmed'
assert 'PASS real APK bytes:' in (out/'seed-migration-tests.txt').read_text()
assert 'ac9eaf691a3447276b2a27ea924c8da35eee711a170607c01a5347cfa5b1cf84' in (out/'signature.txt').read_text()
badging=(out/'badging.txt').read_text()
package=re.search(r"package: name='([^']+)' versionCode='([^']+)' versionName='([^']+)'",badging)
assert package and package.group(1)=='smartedtv.full'
assert 'armeabi-v7a' in badging and 'arm64-v8a' in badging
version_code,version_name=package.group(2),package.group(3)
source_commit='72c20b13e2348a6e695ecd651dfc8e6014580f19'
rows=['| Consulta nativa real | Itens | Resultado |','|---|---:|---|']
for row in n['rows']:
 status=('timeout (não aprovado)' if 'TimeoutError' in row['transport_error'] else 'falha do cliente de diagnóstico (não aprovado)') if row.get('transport_error') else 'erro (não aprovado)' if row.get('error') else 'retorno vazio' if not row['files'] else 'respondeu; não comprova playback'
 rows.append('| %s | %d | %s |'%(row['label'],row['files'],status))
text='''# SMARTEDTV — recuperação do preparo Brazuca, candidato de teste

**Não é uma aprovação completa de todas as categorias, imagens, Favoritos ou reprodução.** A matriz abaixo registra respostas reais no Android, inclusive falhas e timeouts. Não foi utilizado catálogo simulado.

## Correção confirmada

O APK anterior alterou dois arquivos do perfil sem respeitar o manifesto hash-pinned do instalador nativo. A cópia do perfil inteiro falhava: Brazuca/dependências ausentes e sem chegar ao aviso original de conteúdo pronto. O candidato restaura o contrato dos 2.136 arquivos; o Android confirmou instalação do perfil, Brazuca habilitado e prontidão do bootstrap. A Home devolveu filmes reais.

A atualização original do Brazuca continua ativa. Sua revisão 14.11.26 foi observada substituindo o arquivo principal e retirando hooks VAST no primeiro candidato, que NÃO foi publicado. Agora a migração existente reconhece exatamente essa revisão e se reaplica pelo SaveToFolder original após a gravação. Versões remotas/locais desconhecidas não são sobrescritas: não se garante a preservação dos hooks em futuras revisões ainda não reconhecidas. Android confirmou os nove handoffs presentes após os testes e o hash do provider entre os payloads migrados validados.

## Preservação

Somente quatro entradas do APK VAST anterior mudam: dois seeds originais e dois arquivos de dados da migração. Fontes Python de todos os addons de sistema, incluindo controlador/motor VAST, tracking, smart_ads, player/live, VIP, checkout, Home/categorias/Favoritos, mais todos os DEX, bibliotecas, recursos e manifesto Android permanecem idênticos. Não há outro ad controller, novo player, catálogo embutido, troca de endpoints, alteração de DNS/proxy/TLS ou limpeza de dados.

Pacote smartedtv.full, certificado anterior, ARMv7 e ARM64 mantidos. Não desinstale nem limpe os dados. O AdMob permanece desativado como na base: os sete componentes desabilitados do manifesto e o motor VAST/ClickAdilla são preservados byte a byte. O instalador nativo original não foi reescrito; a atualização sobre perfis com dados próprios e o comportamento em aparelho físico ainda não foram aprovados neste ensaio.

## Testes aprovados e evidências

- Contrato do instalador: 5 testes controlados; perfil com 2.136 arquivos e zero divergências na auditoria do APK.
- Regressões VAST: 16 testes controlados (não são ciclos reais de anúncios).
- Migração nos bytes reais dos APKs: variantes anteriores, atualização observada via SaveToFolder, idempotência e preservação de versão local desconhecida.
- Cliente JSON-RPC: 5 testes controlados; classificação de evidência ADB indisponível: 2 testes controlados.
- Assinatura/certificado, alinhamento e identidade/arquiteturas conferidos no build; publicação verifica novamente SHA e auditoria.
- Instalação nativa, bootstrap pronto e nove hooks na revisão Brazuca 14.11.26: evidência do run 46789951795, preservada nos anexos.

## Consultas no Android

'''+ '\n'.join(rows)+'\n\nFavoritos (operações nativas, somente no emulador descartável): `'+json.dumps(n.get('favorites_roundtrip') or {'status':'não executado; sem amostra válida de Filmes neste ensaio'},ensure_ascii=False)+'`. ACK não é confirmação de gravação; o diagnóstico verifica o arquivo nativo e a listagem.\n\n## Identidade e limites\n\n- APK: `SMARTEDTV-universal.apk`\n- Versão Android: `'+version_name+'` / versionCode `'+version_code+'` (mantidos, sem reconstrução). Identificador distinto de entrega: `smarted-home-brazuca-46789951795-1`.\n- Commit exato do APK: `'+source_commit+'`\n- SHA-256: `'+digest+'`\n- Run de build/testes: https://github.com/edinhoms97-creator/SMARTED/actions/runs/'+run+'\n- Estado das consultas: `'+n['status']+'`\n- Recheck posterior 46792348249: ping e registro do addon responderam; as consultas seguintes e as leituras ADB expiraram. Falha de execução, sem aprovação de catálogo/Favoritos; estado dos hooks desconhecido nesse recheck (o marcador textual timeout não é um provider).\n- O cliente de laboratório foi corrigido para UTF-8 incremental e para não interpretar leituras ADB falhas como ausência de hooks. Nenhuma mudança no APK foi feita por essas correções da ferramenta.\n- Pendente: conteúdo completo de Filmes/Séries/Novelas/Animes, add/list/remove nativo de Favoritos, captura visual dos avisos transitórios e teste de atualização sobre perfil real existente.\n- Testes controlados não comprovam reprodução ou pixels de anúncio. Não houve aprovação de ciclos VOD/Live, imagens renderizadas ou aparelho físico.\n- Publicação copia o artefato assinado exato, sem reconstruir/reassinar e sem substituir releases anteriores.\n'
(out/'INSTALLATION.md').write_text(text)
(out/'native-summary.json').write_text(json.dumps({k:n.get(k) for k in ('apk_sha256','status','startup_milestones','native_seed_events','runtime_vast_hooks','favorites_roundtrip','rows')},indent=2,ensure_ascii=False)+'\n')
print('::notice title=Home publication identity::'+json.dumps(dict(apk_sha256=digest,native_status=n['status'],version_name=version_name,version_code=version_code,source_commit=source_commit,full_catalog_approved=False,vast_hooks=h,run=run)))
