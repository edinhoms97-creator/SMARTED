#!/usr/bin/env python3
"""Controlled actual patched Python return; never live SDK/network/player proof."""
import ast,contextlib,importlib.util,json,os,sys,tempfile,threading,types,unittest,uuid,zipfile
from pathlib import Path
from unittest.mock import patch
import patch_live_admob_dropbox as p


def sources():
 candidate=os.environ.get('LIVE_CANDIDATE_APK');base=os.environ.get('LIVE_BASE_APK')
 if candidate:
  with zipfile.ZipFile(candidate) as z:return {n:z.read(p.PREFIX+n).decode() for n in ('smart_ads.py','ad_return.py','live_return.py','welcome_dropbox.py')}|{'welcome.py':z.read(p.WELCOME).decode()}
 b=json.loads(Path('.cache/live-admob-dropbox/inspection.json').read_text())
 return {n:p.transform(n,b[n]) for n in ('smart_ads.py','ad_return.py')}|{'welcome.py':p.transform('welcome.py',b[p.WELCOME]),'welcome_dropbox.py':Path('android-build/live-admob-dropbox/welcome_dropbox.py').read_text(),'live_return.py':Path('.cache/vast-external-only/reference/live_return.py').read_text()}

class ReturnTests(unittest.TestCase):
 def setUp(self):
  self.src=sources();self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.t=0.;self.selection='channel-selection-a';self.focus=False;self.steps=0;self.schedule=None;self.calls=[];self.path='https://provider.invalid/a.ts?token=one|User-Agent=Exact';self.playing=True;self.events=[]
  lab=self
  class Item:
   def __init__(self,path=lab.path):self.path=path;self.props={'inputstream':'inputstream.adaptive','custom':'exact','original_listitem_url':'plugin://provider/?channel=a&token=one'}
   def getPath(self):return self.path
   def getProperty(self,k):return self.props.get(k,'')
   def setProperty(self,k,v):self.props[k]=v
  self.item=Item()
  class Playlist:
   def getposition(self):return 0
   def __getitem__(self,i):return lab.item
   def clear(self):lab.calls.append('clear')
   def add(self,path,item):lab.calls.append(('add',path,item))
  self.playlist=Playlist()
  class Player:
   def getPlayingFile(self):return lab.path
   def isPlayingVideo(self):return lab.playing
   def isPlaying(self):return lab.playing
   def getPlayingItem(self):return lab.item
   def getTime(self):return 0.
   def seekTime(self,value):lab.calls.append(('seek',value))
   def stop(self):lab.calls.append('stop');lab.playing=False;lab.path=''
   def play(self,playlist):lab.calls.append(('play',playlist));lab.playing=True
  self.player=Player()
  def sleep(ms):
   self.t+=ms/1000.;self.steps+=1
   if self.schedule:self.schedule()
  xbmc=types.SimpleNamespace(Player=Player,PLAYLIST_VIDEO=1,PlayList=lambda *a:self.playlist,sleep=sleep,Monitor=lambda:types.SimpleNamespace(abortRequested=lambda:False),getInfoLabel=lambda label:'Canal A' if 'ChannelName' in label else '',getCondVisibility=lambda condition:self.focus if condition=='System.HasFocus' else False)
  if os.environ.get('LIVE_CANDIDATE_APK'):
   with zipfile.ZipFile(os.environ['LIVE_CANDIDATE_APK']) as z:selection_source=z.read(p.PREFIX+'selection_vast.py').decode()
  else:selection_source=json.loads(Path('.cache/live-admob-dropbox/inspection.json').read_text())['selection_vast.py']
  window=types.SimpleNamespace(getProperty=lambda key:self.selection,setProperty=lambda key,value:setattr(self,'selection',value))
  selection_scope={'_window':lambda:window,'CURRENT':'current','_ATTEMPTED':set(),'_identity':contextlib.nullcontext,'uuid':uuid}
  tree=ast.parse(selection_source);tree.body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('resume_route','begin')];exec(compile(tree,'<actual-resume-selection>','exec'),selection_scope);self.selection_scope=selection_scope
  self.mods={'xbmc':xbmc,'xbmcgui':types.SimpleNamespace(ListItem=Item),'xbmcvfs':types.SimpleNamespace(translatePath=lambda path:self.tmp.name),'selection_vast':types.SimpleNamespace(identity=lambda:self.selection,resume_route=selection_scope['resume_route'],_identity=contextlib.nullcontext),'ads_regra':types.SimpleNamespace(concluir_anuncio=lambda:self.events.append('dismissal'),cancelar_anuncio=lambda:self.events.append('failure')),'ao_vivo':types.SimpleNamespace(extrair_url_proxy=lambda u:u,eh_ao_vivo=lambda path:True),'vast_live':types.SimpleNamespace(_matches=lambda a,b:a==b)}
  self.patch=patch.dict(sys.modules,self.mods);self.patch.start();self.addCleanup(self.patch.stop)
  module=types.ModuleType('live_return');exec(self.src['live_return.py'],module.__dict__);sys.modules['live_return']=module;self.addCleanup(lambda:sys.modules.pop('live_return',None))
  scope={};exec(self.src['ad_return.py'],scope);scope['time']=types.SimpleNamespace(monotonic=lambda:self.t,sleep=lambda seconds:sleep(seconds*1000))
  self.r=scope['Retomada']();self.state={'ao_vivo':True,'caminho':self.path,'canal':'Canal A','posicao':15.,'selection':self.selection,'admob_live':'a'*32}
  self.state['live_saved']=module.capture(self.state);self.r.pendente=self.state;self.r._live_receipt(self.state,'waiting')
 def native(self,event):
  Path(self.tmp.name,'admob-live-result.json').write_text(json.dumps({'token':self.state['admob_live'],'event':event}))
 def play_count(self):return sum(isinstance(x,tuple) and x[0]=='play' for x in self.calls)
 def test_real_dismissal_then_focus_releases_before_exact_channel_once(self):
  def schedule():
   self.assertEqual(self.play_count(),0)
   if self.steps==2:self.native('dismissed')
   if self.steps==4:self.focus=True;self.schedule=None
  self.schedule=schedule;self.r.vigiar(self.player,self.state)
  self.assertEqual(self.play_count(),1);self.assertEqual(self.calls[0],'stop');self.assertEqual(self.events,['dismissal'])
  add=next(x for x in self.calls if isinstance(x,tuple) and x[0]=='add');self.assertEqual(add[1],'plugin://provider/?channel=a&token=one&smarted_vast_resume='+self.selection);self.assertIs(add[2],self.item);self.assertEqual(self.item.props['inputstream'],'inputstream.adaptive');self.assertEqual(self.item.props['custom'],'exact')
 def test_new_selection_never_reopens_old_channel(self):
  self.schedule=lambda:setattr(self,'selection','channel-selection-b');self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0)
 def test_new_selection_during_teardown_does_not_play_old(self):
  self.focus=True;self.native('dismissed');self.schedule=lambda:setattr(self,'selection','channel-selection-c');self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0)
 def test_failed_closed_timeout_recover_without_faking_dismissal(self):
  for event in ('failed','closed','waiting'):
   self.calls=[];self.events=[];self.r.pendente=self.state;self.playing=False;self.path='';self.focus=True;self.native(event)
   self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),1,event);self.assertEqual(self.events,['failure'])
 def test_stale_receipt_wrong_token_never_counts_as_dismissal(self):
  self.focus=True;Path(self.tmp.name,'admob-live-result.json').write_text(json.dumps({'token':'b'*32,'event':'dismissed'}));self.r.vigiar(self.player,self.state);self.assertEqual(self.events,['failure'])
 def test_return_suppresses_duplicate_callbacks_new_manual_selection_is_normal(self):
  self.focus=True;self.native('dismissed');self.r.vigiar(self.player,self.state)
  self.assertTrue(self.r.e_volta('new-resolved-stream','Canal A'));self.assertTrue(self.r.e_volta('new-resolved-stream','Canal A'))
  self.selection='manual-reselect-same-channel';self.assertFalse(self.r.e_volta(self.state['caminho'],'Canal A'))
 def test_actual_monitor_return_skips_ad_but_new_manual_same_channel_requests(self):
  self.focus=True;self.native('dismissed');self.r.vigiar(self.player,self.state)
  node=next(n for n in ast.walk(ast.parse(self.src['smart_ads.py'])) if isinstance(n,ast.FunctionDef) and n.name=='_talvez_mostrar')
  attempts=[]
  scope={'usar_vast':lambda:False,'_e_video':lambda player:True,'xbmc':self.mods['xbmc'],'time':types.SimpleNamespace(monotonic=lambda:self.t),'_normalizar_caminho_chave':lambda path:path,'_chave_conteudo':lambda path:path,'ads_regra':self.mods['ads_regra'],'mostrar_preroll':lambda *a,**kw:attempts.append(kw) or True}
  exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual-monitor>','exec'),scope)
  mon=types.SimpleNamespace(_em_vast=False,_caminho=lambda:self.state['caminho'],ultimo_caminho=self.state['caminho'],_ate_ignorar_volta_vast=0.,_retomada=lambda:self.r,_garantir_player_tela_cheia=lambda:None,_vigiar_imagem=lambda path:None,sessao=1,intervalo=0,log=None,_disparar=lambda *a:True)
  mon._limpar_retomada=lambda:setattr(mon,'sessao',mon.sessao+1)
  scope['_talvez_mostrar'](mon);scope['_talvez_mostrar'](mon);self.assertEqual(attempts,[]);self.assertEqual(self.events,['dismissal'])
  self.selection='new-manual-same-channel';scope['_talvez_mostrar'](mon);self.assertEqual(len(attempts),1)
 def test_actual_frequency_gate_requests_new_manual_same_channel_without_stopped(self):
  self.focus=True;self.native('dismissed');self.r.vigiar(self.player,self.state)
  if os.environ.get('LIVE_CANDIDATE_APK'):
   with zipfile.ZipFile(os.environ['LIVE_CANDIDATE_APK']) as z:rules=z.read(p.PREFIX+'ads_regra.py').decode()
  else:rules=Path('.cache/vast-external-only/reference/ads_regra.py').read_text()
  rule=types.ModuleType('controlled_actual_ads_regra');exec(rules,rule.__dict__)
  attempts=[];scope={'usar_vast':lambda:False,'_e_video':lambda player:True,'xbmc':self.mods['xbmc'],'time':types.SimpleNamespace(monotonic=lambda:self.t,time=lambda:self.t),'_normalizar_caminho_chave':lambda path:path,'_chave_conteudo':lambda path:path,'ads_regra':rule,'vip_ativo':lambda:False,'ATIVIDADE_PREROLL':'existing-preroll','_LOCK_OPORTUNIDADE':threading.RLock()}
  tree=ast.parse(self.src['smart_ads.py']);tree.body=[n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name in ('_talvez_mostrar','_limpar_retomada','esquecer','mostrar_preroll')];exec(compile(tree,'<actual-monitor-and-frequency>','exec'),scope)
  mon=types.SimpleNamespace(_em_vast=False,_caminho=lambda:self.state['caminho'],ultimo_caminho=self.state['caminho'],_ate_ignorar_volta_vast=0.,_retomada=lambda:self.r,_garantir_player_tela_cheia=lambda:None,_vigiar_imagem=lambda path:None,sessao=1,intervalo=0,log=None,_disparar=lambda *a:attempts.append('ad-request') or True)
  mon._limpar_retomada=lambda:scope['_limpar_retomada'](mon)
  scope['_ultima_sessao']=1;scope['_ultimo_caminho_preroll']=self.state['caminho'];rule.abrir_troca(self.state['caminho']);rule.reservar_tentativa(self.state['caminho'])
  scope['_talvez_mostrar'](mon);self.assertEqual(attempts,[])
  self.selection='new-manual-same-channel-no-stopped';scope['_talvez_mostrar'](mon);self.assertEqual(attempts,['ad-request'])
  scope['_talvez_mostrar'](mon);self.assertEqual(attempts,['ad-request'])
 def test_actual_plugin_reentry_reuses_selection_manual_reselect_creates_new(self):
  self.focus=True;self.native('dismissed');self.r.vigiar(self.player,self.state)
  route=next(x[1] for x in self.calls if isinstance(x,tuple) and x[0]=='add')
  query='?'+route.split('?',1)[1];before=self.selection
  with patch.object(sys,'argv',['plugin://provider/','1',query]):self.assertEqual(self.selection_scope['begin'](),before)
  self.assertEqual(self.selection,before)
  with patch.object(sys,'argv',['plugin://provider/','1','?channel=a&token=one']):self.assertNotEqual(self.selection_scope['begin'](),before)
 def test_slow_live_buffer_and_reconnect_do_not_expire_return_owner(self):
  self.focus=True;self.native('dismissed');self.r.vigiar(self.player,self.state);self.t+=3600.
  self.assertTrue(self.r.e_volta(self.state['caminho'],'Canal A'))
  self.selection='manual-selection-next';self.assertFalse(self.r.e_volta(self.state['caminho'],'Canal A'))
 def test_stopped_under_native_overlay_keeps_pending_but_user_stop_cancels(self):
  self.assertTrue(self.r.live_stop_owned());self.focus=True;self.assertFalse(self.r.live_stop_owned());self.r.cancelar();self.assertIsNone(self.r.guardado())
 def test_cancelled_and_shutdown_no_resurrection(self):
  self.r.cancelar();self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0)
 def test_no_focus_timeout_does_not_play_behind_ad(self):
  self.native('dismissed');self.r.vigiar(self.player,self.state);self.assertEqual(self.play_count(),0);self.assertEqual(self.events,[])
 def test_existing_vod_seek_resume_still_works(self):
  state=dict(self.state,ao_vivo=False,posicao=15.)
  self.assertEqual(self.r.corrigir(self.player,state),15.)
  self.assertIn(('seek',15.),self.calls)
 def test_vod_and_vast_functions_preserved_exactly(self):
  base=os.environ.get('LIVE_BASE_APK')
  if base:
   with zipfile.ZipFile(base) as z:b={n:z.read(p.PREFIX+n).decode() for n in ('smart_ads.py','ad_return.py')};b['welcome.py']=z.read(p.WELCOME).decode()
  else:
   b=json.loads(Path('.cache/live-admob-dropbox/inspection.json').read_text());b['welcome.py']=b[p.WELCOME]
  allowed={'smart_ads.py':{'_disparar','_talvez_mostrar','onPlayBackStopped'},'ad_return.py':{'cancelar','e_volta','vigiar'},'welcome.py':{'_compartilhar','_baixar_apk','_atualizar','onClick'}}
  for filename,names in allowed.items():
   def functions(s):return {n.name:ast.get_source_segment(s,n) for n in ast.walk(ast.parse(s)) if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef))}
   before,after=functions(b[filename]),functions(self.src[filename])
   for name in before:
    if name not in names:self.assertEqual(before[name],after[name],filename+':'+name)
   if filename=='welcome.py':self.assertEqual(before['onClick'].replace('elif control_id == 121:\n            self._abrir_dropbox()', 'elif control_id == 121:\n            self._compartilhar()'),after['onClick'])

class WelcomeClickTests(unittest.TestCase):
 def test_actual_three_welcome_button_clicks_dispatch_correct_actions(self):
  source=sources()['welcome.py'];node=next(n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.FunctionDef) and n.name=='onClick')
  scope={'_log':lambda *a:None,'PROP_DIALOGO':'dialog'};exec(compile(ast.Module(body=[node],type_ignores=[]),'<actual-welcome-click>','exec'),scope)
  calls=[];dialog=types.SimpleNamespace(getProperty=lambda key:'',_compartilhar=lambda:calls.append('share'),_baixar_apk=lambda:calls.append('download'),_atualizar=lambda:calls.append('update'))
  for control in (121,122,123):scope['onClick'](dialog,control)
  self.assertEqual(calls,['share','download','update'])

class DropboxTests(unittest.TestCase):
 def setUp(self):
  self.src=sources()['welcome_dropbox.py'];self.calls=[];lab=self
  class Thread:
   def __init__(self,target,**kwargs):self.target=target
   def start(self):self.target()
  self.vip=types.SimpleNamespace(_compartilhar_texto=lambda text:self.calls.append(('share',text)) or True,abrir_url=lambda url,*a:self.calls.append(('open',url)) or True,download_update=lambda url:self.calls.append(('download',url)) or '/fixed/app.apk')
  self.mods={'vip':self.vip,'xbmc':types.SimpleNamespace(executebuiltin=lambda text:self.calls.append(('intent',text)),log=lambda *a:None,LOGWARNING=2),'xbmcgui':types.SimpleNamespace(Dialog=lambda:types.SimpleNamespace(notification=lambda *a:None))}
  self.patch=patch.dict(sys.modules,self.mods);self.patch.start();self.addCleanup(self.patch.stop)
  self.scope={};exec(self.src,self.scope);self.scope['threading']=types.SimpleNamespace(Thread=Thread)
 def test_all_three_actions_same_real_dropbox_file_no_github(self):
  self.assertTrue(self.scope['compartilhar']());self.assertTrue(self.scope['baixar']());self.assertTrue(self.scope['atualizar']())
  self.assertIn('ixfw289m0sibcyfyrxf9g/SMARTEDTV.apk',str(self.calls));self.assertIn('&dl=0',str(self.calls));self.assertIn('&dl=1',str(self.calls));self.assertNotIn('github',str(self.calls).lower());self.assertIn('smarted.dropbox.UPDATE',str(self.calls))
 def test_download_failure_has_no_installer_or_fallback(self):
  self.vip.download_update=lambda url:None;self.scope['atualizar']();self.assertEqual(self.calls,[])

if __name__=='__main__':unittest.main(verbosity=2)
