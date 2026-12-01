#!/usr/bin/env python3
"""Controlled external-player tests; never imports or patches VAST modules."""
import ast,hashlib,json,os,types,unittest
from pathlib import Path
SOURCE=Path(os.environ.get('EXTERNAL_REFERENCE_SOURCE','.cache/vast-external-only/reference/ao_vivo.py'))
EXPECTED='a4bed2804d3d3b9e74462e5cb19aa23b6451b02200e87ab4aa5a09ac607d2a9c'

def load(source,change='',initial_ad=False):
    tree=ast.parse(source);env={};exec(compile(ast.Module(body=[n for n in tree.body if isinstance(n,(ast.FunctionDef,ast.Assign))],type_ignores=[]),'<external-only>','exec'),env)
    state={'time':0.,'path':'https://fixture.invalid/channel-a.ts|Header=kept','playing':True,'ad':initial_ad,'effects':[],'image':False,'fallback':False}
    class Player:
        def isPlayingVideo(self):return state['playing']
        def getPlayingFile(self):return state['path']
        @property
        def _em_vast(self):return state['ad']
    player=Player()
    def sleep(seconds):
        state['time']+=seconds
        if change=='vod':state['path']='https://fixture.invalid/movie.mp4'
        elif change=='channel':state['path']='https://fixture.invalid/channel-b.ts'
        elif change=='stop':state['playing']=False
        elif change=='ad':state['ad']=True;state['path']='https://fixture.invalid/ad.mp4'
    def mark(log):state['effects'].append('persist');state['fallback']=True
    env.update(time=types.SimpleNamespace(time=lambda:state['time'],sleep=sleep),xbmc=types.SimpleNamespace(LOGWARNING=2),
        eh_ao_vivo=lambda path:path.endswith('.ts') or '.ts|' in path,tem_imagem=lambda:state['image'],tem_audio=lambda:True,
        fallback_ligado=lambda:state['fallback'],aplicar_fallback=lambda log:state['effects'].append('surface-setting'),
        marcar_fallback=mark,_tocar_de_novo=lambda path:state['effects'].append(('play',path)) or True)
    return env,player,state

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=SOURCE.read_text();assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==EXPECTED
        from patch_external_live_ownership import transform
        cls.fixed=transform(cls.original)
    def run_case(self,fixed=True,change='',initial_ad=False):
        env,p,state=load(self.fixed if fixed else self.original,change,initial_ad)
        original=state['path'];result=env['vigiar'](p,original,espera=2);return result,state,original
    def test_proven_original_old_channel_reopens_over_new_channel(self):
        result,state,old=self.run_case(False,'channel');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_proven_original_old_channel_reopens_over_vod(self):
        result,state,old=self.run_case(False,'vod');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_proven_original_watcher_can_interrupt_ad(self):
        result,state,old=self.run_case(False,'ad');self.assertEqual(result,'reaberto');self.assertIn(('play',old),state['effects'])
    def test_new_channel_not_replaced(self):
        result,state,_=self.run_case(True,'channel');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_vod_not_replaced(self):
        result,state,_=self.run_case(True,'vod');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_ad_cycle_not_interrupted(self):
        for change in ('ad',''):
            result,state,_=self.run_case(True,change,initial_ad=not change);self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_stop_ends_watcher(self):
        result,state,_=self.run_case(True,'stop');self.assertEqual(result,'ignorado');self.assertEqual(state['effects'],[])
    def test_existing_no_image_policy_not_replaced(self):
        for fixed in (False,True):
            result,state,old=self.run_case(fixed);self.assertEqual(result,'reaberto');self.assertEqual(state['effects'],['surface-setting','persist',('play',old)])
    def test_visible_channel_never_reopened(self):
        env,p,state=load(self.fixed);state['image']=True;self.assertEqual(env['vigiar'](p,state['path']), 'ok');self.assertEqual(state['effects'],[])
    def test_vod_initial_ignored(self):
        env,p,state=load(self.fixed);state['path']='https://fixture.invalid/movie.mp4';self.assertEqual(env['vigiar'](p,state['path']), 'ignorado');self.assertEqual(state['effects'],[])
    def test_after_restart_and_consecutive_recovery(self):
        for _ in range(5):
            result,state,old=self.run_case(True);self.assertEqual(sum(isinstance(x,tuple) and x[0]=='play' for x in state['effects']),1)
        env,p,state=load(self.fixed);state['fallback']=True;self.assertEqual(env['vigiar'](p,state['path'],espera=2),'sem-imagem');self.assertEqual(state['effects'],[])
    def test_failure_and_future_attempt_external_only(self):
        env,p,state=load(self.fixed);env['_tocar_de_novo']=lambda path:False
        self.assertEqual(env['vigiar'](p,state['path'],espera=2),'sem-imagem')
        result,state,_=self.run_case(True);self.assertEqual(result,'reaberto')
    def test_scope_other_functions_exact_ast(self):
        defs=lambda text:{n.name:ast.dump(n) for n in ast.walk(ast.parse(text)) if isinstance(n,ast.FunctionDef)}
        a,b=defs(self.original),defs(self.fixed)
        self.assertEqual(set(b)-set(a),{'_vigia_ainda_e_dono'})
        for name,value in a.items():
            if name!='vigiar':self.assertEqual(value,b[name],name)
        self.assertNotIn('import smart_ads',self.fixed);self.assertNotIn('import ads_vast',self.fixed)

if __name__=='__main__':unittest.main(verbosity=2)
