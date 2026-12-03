#!/usr/bin/env python3
"""Static-only contract documentation. Never imports or runs frozen modules."""
import ast,hashlib,json,sys
from pathlib import Path
root,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
checks=[];modules={}
def named(tree,name):return next(n for n in ast.walk(tree) if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name==name)
def calls(node):return sorted({ast.unparse(n.func) for n in ast.walk(node) if isinstance(n,ast.Call)})
def check(name,value):
    checks.append({'check':name,'passed':bool(value)})
    if not value:raise ValueError('Reference contract not found: '+name)
trees={}
for p in root.glob('*.py'):
    tree=ast.parse(p.read_text());trees[p.name]=tree
    modules[p.name]={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'imports':sorted({(n.module or '') if isinstance(n,ast.ImportFrom) else a.name for n in ast.walk(tree) if isinstance(n,(ast.Import,ast.ImportFrom)) for a in (n.names if isinstance(n,ast.Import) else [type('Module',(),{'name':n.module or ''})()])}),'functions':[{ 'name':n.name,'line':n.lineno,'parameters':[a.arg for a in n.args.args],'calls':calls(n)} for n in tree.body if isinstance(n,ast.FunctionDef)]}
s=trees['smart_ads.py'];v=trees['ads_vast.py'];live=trees['vast_live.py'];ret=trees['live_return.py'];service=trees['service.py'];ao=trees['ao_vivo.py']
check('service.main calls original smart_ads.iniciar_monitor', 'smart_ads.iniciar_monitor' in calls(named(service,'main')))
check('service.main retains original boot thread callback', any(isinstance(n,ast.Attribute) and n.attr=='abertura_depois_do_boot' for n in ast.walk(named(service,'main'))))
check('normal VOD/live ad entry is exibir_e_devolver','ads_vast.exibir_e_devolver' in calls(named(s,'tocar_anuncio_de_video')))
check('monitor onAVStarted uses original eligibility path','self._talvez_mostrar' in calls(named(s,'onAVStarted')))
check('monitor image helper calls ao_vivo.iniciar','ao_vivo.iniciar' in calls(named(s,'_vigiar_imagem')))
check('normal dispatch creates original worker', 'threading.Thread' in calls(named(s,'_disparar')))
check('VOD/live dispatcher calls existing live wrapper','exibir_e_devolver_live' in calls(named(v,'exibir_e_devolver')))
check('live wrapper calls original exibir','vast.exibir' in calls(named(live,'exibir_e_devolver_live')))
check('completed live return uses existing external helper','reopen' in calls(named(live,'exibir_e_devolver_live')))
check('live return opens one native player call',sum(isinstance(n,ast.Call) and ast.unparse(n.func)=='player.play' for n in ast.walk(named(ret,'reopen')))==1)
check('live return reads original monitor instead of replacing it','_monitor' in calls(named(ret,'reopen')))
check('external image checker does not request ads',not any(any(t in c for t in ('ads_vast','mostrar_preroll','exibir_e_devolver')) for c in calls(named(ao,'vigiar'))))
check('frozen VAST uses legacy ao_vivo open without watcher token','ao_vivo._tocar_de_novo' in calls(named(v,'_smarted_restaurar_original')))
check('frozen ad_return also uses legacy ao_vivo open','ao_vivo._tocar_de_novo' in calls(trees['ad_return.py']))
constants={}
for file in ('ads_regra.py','ads_vast.py','smart_ads.py'):
    constants[file]={}
    for n in trees[file].body:
        if isinstance(n,ast.Assign):
            for target in n.targets:
                if isinstance(target,ast.Name) and target.id in ('INTERVALO','VAST_TAG_PADRAO','TEMPO_MAXIMO_ANUNCIO','ESPERA_INICIO','TIMEOUT_HTTP','PROFUNDIDADE_WRAPPER','MOTOR_VAST') and isinstance(n.value,ast.Constant):constants[file][target.id]=n.value.value
report={'method':'AST read only; no imports/monkeypatch/callback simulation of protected modules','checks':checks,'modules':modules,'runtime_constants_not_legacy_comments':constants,'all_contract_checks_passed':all(x['passed'] for x in checks),'runtime_service_or_provider_success_claimed':False}
(out/'frozen-contract.json').write_text(json.dumps(report,indent=2)+'\n')
print('::notice title=Frozen VAST external contracts::'+json.dumps({'checks':checks,'constants':constants,'all_passed':report['all_contract_checks_passed']}))
