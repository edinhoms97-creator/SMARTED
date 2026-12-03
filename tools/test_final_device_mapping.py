#!/usr/bin/env python3
"""Cross-check the 17 JVM scenarios against the ACTUAL Kodi classifier/router.
All Android/Kodi signals are explicit fixtures, NOT measurements from hardware.
No SDK is loaded, initialized or asked for an ad. Historical JVM results are
asserted outputs from CI 46911563832, not a new JVM execution by this script.
"""
import ast,contextlib,hashlib,json,os,re,sys,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from patch_final_device_ads import PREFIX,variant,smart
ROOT=Path(__file__).resolve().parent.parent
TYPES=['Celular','Tablet convencional','Tablet convencional','Celular','Celular','Tablet convencional genérico','Smart TV com touchscreen','Smart TV sem sinal de touchscreen','TV Box com touchscreen/GMS','Fire TV Stick','TV Box','TV Box','Projetor/TV Android','Android TV/Shield','TV/Stick Leanback','TV Box','Smart TV com ROM declarada phone']


def production_source():
    apk=os.environ.get('FINAL_BASE_APK')
    if apk:
        with zipfile.ZipFile(apk) as archive:return archive.read(PREFIX+'variante.py').decode(),archive.read(PREFIX+'smart_ads.py').decode()
    bundle=json.loads((ROOT/'.cache/device-final/inspection.json').read_text())
    return bundle['variante.py'],bundle['smart_ads.py']


def cases():
    text=(ROOT/'tools/DeviceAdGateTest.java').read_text()
    rows=re.findall(r'check\((true|false), (true|false), "([^"]*)", "([^"]*)"\);',text)
    assert len(rows)==17
    return [dict(case=i+1,category=TYPES[i],expected_network='AdMob' if expected=='true' else 'VAST',native_mobile_allowed=expected=='true',television=tv=='true',characteristics=chars,model=model) for i,(expected,tv,chars,model) in enumerate(rows)]


def evaluate(source,router_source,case,generic_hardware=None):
    module=types.ModuleType('checked_variant');exec(compile(source,'<actual-variante.py>','exec'),module.__dict__)
    props={'ro.product.model':case['model'],'ro.build.characteristics':case['characteristics']}
    if generic_hardware:props['ro.board.platform']=generic_hardware
    features=set()
    if case['television']:features.add('android.hardware.type.television')
    if 'touch' in case['model'].lower():features.add('android.hardware.touchscreen')
    friendly='Tablet' if case['characteristics']=='tablet' else ''
    props_window={}
    window=types.SimpleNamespace(getProperty=lambda k:props_window.get(k,''),setProperty=lambda k,v:props_window.update({k:v}))
    selection=types.SimpleNamespace(_identity=contextlib.nullcontext,_window=lambda:window)
    # Execute the actual app router function, not a duplicated routing formula.
    scope={'_variante':module,'MOTOR_ADMOB':'admob','MOTOR_VAST':'vast'}
    node=next(n for n in ast.parse(smart(router_source)).body if isinstance(n,ast.FunctionDef) and n.name=='motor_anuncio')
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual-motor_anuncio>','exec'),scope)
    actual_classifier=module.classificar_dispositivo
    def classify():return actual_classifier(arquivos_prop=[],pastas_perm=[])
    with patch.object(module,'_ler_props_android',return_value=props),patch.object(module,'_ler_features_android',return_value=features),patch.object(module,'_condicao_plataforma_especifica',return_value=False),patch.object(module,'_condicao',return_value=False),patch.object(module,'_info',side_effect=lambda key:friendly if key=='System.FriendlyName' else ''),patch.dict(sys.modules,{'selection_vast':selection}):
        kind,reason=classify()
        with patch.object(module,'classificar_dispositivo',side_effect=classify):network=scope['motor_anuncio']()[0]
    return dict(kodi_category=kind,classification_rule=reason,selected_network='AdMob' if network=='admob' else 'VAST',android_features=sorted(features),android_properties=props,kodi_friendly_name=friendly,sdk_initialized=False,ad_request_sent=False)


def report():
    source,router=production_source();updated=variant(source);rows=[]
    for case in cases():
        before=evaluate(source,router,case);after=evaluate(updated,router,case)
        rows.append(dict(**case,before=before,after=after,passed=after['selected_network']==case['expected_network']))
    return dict(method='Controlled fixtures through actual production Kodi classifier and candidate router; no Android runtime or SDK',source_variant_sha256=hashlib.sha256(source.encode()).hexdigest(),candidate_variant_sha256=hashlib.sha256(updated.encode()).hexdigest(),historical_jvm_run=46911563832,historical_jvm_scope='native mobile allow/deny only; not end-to-end network dispatch',new_friendly_name_fixture='Tablet for all scenarios whose Android characteristics are tablet; added to catch UI-label precedence, not part of the old JVM-only test',before_misrouted_cases=[r['case'] for r in rows if r['before']['selected_network']!=r['expected_network']],after_misrouted_cases=[r['case'] for r in rows if not r['passed']],rows=rows,physical_devices_tested=False,sdk_executed=False)


class MappingTests(unittest.TestCase):
    def test_all_17_actual_classifier_routes_match_required_category(self):
        result=report();self.assertEqual(result['after_misrouted_cases'],[])
        self.assertEqual(result['before_misrouted_cases'],[10,11,12,13,14,16])
    def test_generic_tablet_model_cannot_override_known_box_soc(self):
        source,router=production_source()
        case=dict(model='Tablet',characteristics='tablet',television=False)
        self.assertEqual(evaluate(source,router,case,generic_hardware='Amlogic S905X4')['selected_network'],'AdMob')
        actual=evaluate(variant(source),router,case,generic_hardware='Amlogic S905X4')
        self.assertEqual(actual['selected_network'],'VAST')
    def test_conventional_wifi_tablet_remains_admob_without_telephony(self):
        source,router=production_source()
        case=dict(model='Tablet',characteristics='tablet',television=False)
        self.assertEqual(evaluate(variant(source),router,case)['selected_network'],'AdMob')


if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--report':
        result=report();assert not result['after_misrouted_cases']
        target=Path(sys.argv[2]);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        for row in result['rows']:print(row['case'],row['model'],row['after']['kodi_category'],row['after']['classification_rule'],row['after']['selected_network'])
    else:unittest.main(verbosity=2)
