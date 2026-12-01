#!/usr/bin/env python3
"""Controlled fault injection into exact monitor methods, not native ad tests.

App files are never imported, rewritten or installed. Selected AST methods run
with explicit test doubles; no network, real ad playback or tracking is claimed.
"""
import ast
import hashlib
import json
from pathlib import Path
import threading
import types

SMART_SHA = '7483aa2f635e5b59f053589f49b1b2794c9f320901704a36b7b5aadfceac3c36'
RULE_SHA = '9027616e8ae478e25ef0129899e91e24876bba6aa4da760f95038a6be64ec563'


def load_monitor(text, mode):
    if hashlib.sha256(text.encode()).hexdigest()!=SMART_SHA:raise ValueError('Not exact recovered monitor')
    node=next(n for n in ast.parse(text).body if isinstance(n,ast.ClassDef) and n.name=='MonitorPreRoll')
    state={'thread_starts':0,'opens':0,'path':'content-A','cancel':0,'complete_rule_calls':0}
    env={'_BasePlayer':object,'threading':None,'usar_vast':lambda:True,'android':lambda:True,
         'time':types.SimpleNamespace(monotonic=lambda:100.),'esquecer':lambda:None}
    class Thread:
        def __init__(self,target,args,**kw):self.target=target;self.args=args
        def start(self):
            state['thread_starts']+=1
            if mode=='thread-start-failure':raise RuntimeError('injected Thread.start failure')
            self.target(*self.args)
    def open_ad(*args):state['opens']+=1;return mode!='normal-no-fill'
    def normalize(path):
        if mode=='return-key-failure':raise ValueError('injected return-key error')
        return path
    def cancel():state['cancel']+=1
    def conclude():state['complete_rule_calls']+=1
    env.update(threading=types.SimpleNamespace(Lock=threading.Lock,Thread=Thread),
               abrir_anuncio=open_ad,_normalizar_caminho_chave=normalize,
               ads_regra=types.SimpleNamespace(cancelar_anuncio=cancel,concluir_anuncio=conclude))
    exec(compile(ast.Module(body=[node],type_ignores=[]),'<exact-monitor-controlled-faults>','exec'),env)
    monitor=env['MonitorPreRoll']()
    monitor._caminho=lambda:state['path']
    monitor._vigiar_imagem=lambda path:None
    monitor._garantir_player_tela_cheia=lambda:None
    return monitor,state


def reproduce(text, mode):
    m,s=load_monitor(text,mode);error=None
    try:m._disparar('original-activity',None)
    except Exception as e:error=type(e).__name__
    flag=m._em_vast;lock=m._vast_lock.locked()
    s['path']='content-B';m.sessao+=1
    second=m._disparar('original-activity',None) if mode in ('thread-start-failure','return-key-failure') else None
    return {'case':mode,'controlled':True,'native':False,'first_exception':error,
            'em_vast_after_failure':flag,'lock_held_after_failure':lock,
            'next_content_dispatch_result':second,'state':s}


def rules_sequence(text):
    if hashlib.sha256(text.encode()).hexdigest()!=RULE_SHA:raise ValueError('Wrong rules')
    tree=ast.parse(text);env={'time':types.SimpleNamespace(time=lambda:1000.)}
    for node in tree.body:
        if isinstance(node,ast.Assign):
            try:value=ast.literal_eval(node.value)
            except (ValueError,TypeError):continue
            for target in node.targets:
                if isinstance(target,ast.Name):env[target.id]=value
    defs=[n for n in tree.body if isinstance(n,ast.FunctionDef)]
    exec(compile(ast.Module(body=defs,type_ignores=[]),'<exact-rules-controlled-memory>','exec'),env)
    env['_caminho']=lambda:None
    records=[]
    for key in ('movie-A','movie-B','movie-C','channel-A','channel-A','channel-B','channel-C','movie-D'):
        env['abrir_troca'](key);eligible,reason=env['pode_anunciar'](key)
        if eligible:env['reservar_tentativa'](key)
        records.append({'content':key,'eligible':eligible,'reason':reason})
    env['cancelar_anuncio']('movie-D')
    env['abrir_troca']('movie-E-after-failure');retry=env['pode_anunciar']('movie-E-after-failure')
    return {'controlled_in_memory_rules_only':True,'interval':env['INTERVALO'],'selections':records,
            'different_content_after_failure_eligible':retry[0],
            'limits':'No native callbacks, actual ads, HTTP, media, impressions or completion executed. concluir_anuncio is not a complete pixel.'}


def analyze(reference, out):
    reference,out=Path(reference),Path(out);out.mkdir(parents=True,exist_ok=True)
    text=(reference/'smart_ads.py').read_text();rules=(reference/'ads_regra.py').read_text()
    rows=[reproduce(text,m) for m in ('thread-start-failure','return-key-failure','normal-no-fill','normal-success-double')]
    report={'method':'fault injection into hash-verified AST; no source modifications',
            'smart_ads_sha256':SMART_SHA,'ads_regra_sha256':RULE_SHA,'cases':rows,
            'rules':rules_sequence(rules),'application_files_modified':[],
            'physical_root_cause_proven':False,'native_ads_played':0,'production_pixels_sent':0}
    for row in rows[:2]:
        assert row['em_vast_after_failure'] and row['next_content_dispatch_result'] is False
        assert not row['lock_held_after_failure']
    assert all(not row['em_vast_after_failure'] for row in rows[2:])
    (out/'controlled-session-failures.json').write_text(json.dumps(report,indent=2)+'\n')
    return report


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('reference');p.add_argument('out');a=p.parse_args()
    print(json.dumps(analyze(a.reference,a.out),indent=2))
