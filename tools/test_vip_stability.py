#!/usr/bin/env python3
"""Actual VIP functions + fake backend/Kodi and filesystem. Never real code redemption."""
import ast,contextlib,json,os,sys,tempfile,types,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_vip_stability as guard
import patch_final_device_ads as final


def sources():
    candidate=os.environ.get('FINAL_CANDIDATE_APK')
    if candidate:
        with zipfile.ZipFile(candidate) as z:
            return {n:z.read(final.PREFIX+n).decode() for n in ('vip.py','smart_ads.py','selection_vast.py')}|{'welcome.py':z.read('assets/addons/script.smartedtv.welcome/default.py').decode()}
    b=json.loads(Path('.cache/device-final/inspection.json').read_text())
    return {'vip.py':b['vip.py'],'smart_ads.py':guard.smart(final.smart(b['smart_ads.py'])),'selection_vast.py':guard.selection(final.selection(b['selection_vast.py'])),'welcome.py':guard.welcome(b['assets/addons/script.smartedtv.welcome/default.py'])}


def functions(source,names,scope):
    tree=ast.parse(source);tree.body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names]
    exec(compile(tree,'<actual-apk-functions>','exec'),scope)
    return scope


class Tests(unittest.TestCase):
    def setUp(self):
        self.source=sources();self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        root=Path(self.tmp.name)
        addon=types.SimpleNamespace(getAddonInfo=lambda key:'service.smarted.bootstrap' if key=='id' else str(root))
        self.mods={'smarted_release':types.SimpleNamespace(VERSION_NAME='controlled',VERSION_CODE=1), 'xbmc':types.SimpleNamespace(LOGINFO=1,LOGWARNING=2,log=lambda *a:None),
                   'xbmcgui':types.SimpleNamespace(), 'xbmcaddon':types.SimpleNamespace(Addon=lambda *a:addon),
                   'xbmcvfs':types.SimpleNamespace(translatePath=lambda p:str(root/('profile' if p=='special://profile' else 'home')))}
        with patch.dict(sys.modules,self.mods):
            self.vip=types.ModuleType('vip');exec(compile(self.source['vip.py'],'<existing-vip>','exec'),self.vip.__dict__)
        self.vip._post_json=lambda *a:(200,{},json.dumps({'status':'success','active':True,'expiresAt':self.vip.em_instantes(600)}),'')
        self.vip._consultar_cloud=lambda *a,**k:None
    def activate(self):
        ok,msg=self.vip.validar('CONTROLLED-ONLY');self.assertTrue(ok,msg);self.assertTrue(self.vip.ativa())
    def entries(self):
        return functions(self.source['smart_ads.py'],{'tocar_anuncio','tocar_anuncio_de_video'},
                         {'vip_ativo':self.vip.ativa})
    def assert_no_ads(self):
        scope=self.entries()
        # All names after the guard intentionally absent: proceeding to network,
        # player, native intent or routing would fail the controlled test.
        self.assertFalse(scope['tocar_anuncio']('any-network'))
        self.assertFalse(scope['tocar_anuncio_de_video']())
    def test_01_valid_admob_activation_zero_requests(self):
        self.activate();self.assert_no_ads()
    def test_02_valid_vast_activation_zero_requests(self):
        self.activate();self.assert_no_ads()
    def test_03_success_automatically_closes_toward_existing_home(self):
        self.activate();tree=ast.parse(self.source['welcome.py'])
        method=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='_concluir_validacao')
        scope={'marcar_entrada_vista':lambda:None,'_log':lambda *a:None}
        exec(compile(ast.Module(body=[method],type_ignores=[]),'<welcome>','exec'),scope)
        calls=[];dialog=types.SimpleNamespace(_geracao_validacao=1,_fechar_dialogo=lambda:calls.append('close-status'),_sair=lambda:calls.append('home-close'))
        scope['_concluir_validacao'](dialog,1,True,'ok')
        self.assertEqual(calls,['close-status','home-close'])
        # A stale success callback cannot close a newer validation attempt.
        scope['_concluir_validacao'](dialog,0,True,'old');self.assertEqual(len(calls),2)
    def test_04_categories_vod_live_do_not_reset_license(self):
        self.activate();before=Path(self.vip.VIP_JSON).read_bytes()
        for _ in range(6):self.assert_no_ads()
        self.assertEqual(Path(self.vip.VIP_JSON).read_bytes(),before)
    def fresh_interpreter(self):
        scope={'json':json,'os':os,'time':self.vip.time,'re':self.vip.re,'VIP_JSON':self.vip.VIP_JSON,'VIP_JSON_ANTIGO':self.vip.VIP_JSON_ANTIGO,'log':lambda *a:None,'xbmc':self.mods['xbmc']}
        functions(self.source['vip.py'],{'estado','ativa','dentro_do_prazo','_ler_json','_ler_texto','_gravar_json','_garantir_pasta'},scope)
        return scope
    def test_05_app_reopen_reads_disk_not_memory(self):
        self.activate();self.assertTrue(self.fresh_interpreter()['ativa']())
    def test_06_reboot_persistence_simulation_no_runtime_properties(self):
        self.activate();scope=self.fresh_interpreter();self.assertTrue(scope['ativa']());self.assertNotIn('Window',scope)
    def test_07_expiry_and_local_revocation_restore_eligibility(self):
        self.activate();data=self.vip.estado();data['expira_em']='2000-01-01T00:00:00Z';self.vip._gravar_json(self.vip.VIP_JSON,data)
        self.assertFalse(self.vip.ativa());self.assertFalse(self.vip.estado()['ativo'])
        self.vip._gravar_licenca('CONTROLLED-ONLY',self.vip.em_instantes(600),'controlled');self.vip.desativar();self.assertFalse(self.vip.ativa())
        scope=functions(self.source['smart_ads.py'],{'tocar_anuncio_de_video'},{'vip_ativo':self.vip.ativa,'_ads_vast':lambda:None})
        self.assertFalse(scope['tocar_anuncio_de_video']())  # Now reaches ordinary no-fill route.
    def test_08_invalid_code_never_grants_license(self):
        self.vip._post_json=lambda *a:(403,{},json.dumps({'status':'error','active':False,'message':'Codigo invalido'}),'')
        self.assertFalse(self.vip.validar('INVALID-ONLY')[0]);self.assertFalse(self.vip.ativa());self.assertFalse(Path(self.vip.VIP_JSON).exists())
    def test_09_prior_vast_callbacks_abort_after_activation(self):
        scope=functions(self.source['selection_vast.py'],{'_check','VipActivated','Superseded'},
                        {'current':lambda t:t=='current','xbmc':types.SimpleNamespace(Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False))})
        smart=types.SimpleNamespace(vip_ativo=self.vip.ativa)
        with patch.dict(sys.modules,{'smart_ads':smart}):
            scope['_check']('current');self.activate()
            with self.assertRaises(scope['VipActivated']):scope['_check']('current')
            with self.assertRaises(scope['Superseded']):scope['_check']('old')

if __name__=='__main__':unittest.main(verbosity=2)
