#!/usr/bin/env python3
"""Evaluate MAX forecasts and reconstruct notification sequences.
No model fitting, forecast generation, threshold tuning or spatial transfer.
All timestamps are those in the supplied retrospective archive.
"""
from __future__ import annotations
import csv, json, hashlib, math
from pathlib import Path
from collections import defaultdict
from datetime import date, timedelta
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'source_experiment'; OUT=ROOT/'data'/'derived'; OUT.mkdir(parents=True,exist_ok=True)
CHECKS=[]

def rows(path):
    with (SRC/path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,data):
    if not data: raise ValueError(name)
    with (OUT/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
def check(name,x,y,tol=1e-8):
    ok=abs(float(x)-float(y))<=tol
    CHECKS.append(dict(check=name,computed=float(x),supplied=float(y),pass_check=ok))
    if not ok:raise AssertionError(f'{name}: {x} != {y}')
def metric(e):return dict(rmse=float(np.sqrt(np.mean(e*e))),mae=float(np.mean(abs(e))),bias=float(np.mean(e)))
def aggregate(records,group,fields):
    g=defaultdict(list)
    for r in records:g[tuple(r[k] for k in group)].append(r)
    out=[]
    for k,rr in g.items():
        v=dict(zip(group,k));v['n_seeds']=len(rr)
        for f in fields:
            vv=[float(r[f]) for r in rr if r[f] is not None and not math.isnan(float(r[f]))]
            v[f]=float(np.mean(vv)) if vv else None
            v[f+'_min']=min(vv) if vv else None;v[f+'_max']=max(vv) if vv else None
        out.append(v)
    return out

catalog=rows('dados_individuais/F8_G2_EPISODIOS_CATALOGO.csv')
expected_warn=rows('tabelas_auxiliares/F8_G2_ANTECIPACAO.csv')
expected_metric=rows('tabelas_auxiliares/F8_G1_MAX_METRICAS.csv')
allmetrics=[]; cells=[]; horizons=[]; notifications=[]; details=[]; reliability=[]; blackouts=[]; operational=[]; conditional_errors=[]; window_metrics=[]; emission_rows=[]
MODELS={
 'B_MAX_PERS':'Persistence','B_MAX_CLIM':'Climatology','RIDGE_R_U':'Ridge U','RIDGE_R_NP':'Ridge P',
 'LSTM_F4F2_A_CLIM':'LSTM C','LSTM_F4F2_A':'LSTM N',
 'TF25_U':'TF2.5 U','TF25_XREG':'TF2.5 XReg','TF30_U':'TF3 U','TF30_P34_PAST':'TF3 P'}

for mode in ['P0','P1']:
    inp=rows(f'dados_individuais/F7_PREVISOES_PAREADAS_MAX_{mode}.csv')
    g=defaultdict(list)
    for r in inp:g[(r['modelo'],int(r['semente']))].append(r)
    ts=sorted({r['origem'] for r in inp}); ti={t:i for i,t in enumerate(ts)}
    days=np.array([date.fromisoformat(t).toordinal() for t in ts]); n=len(ts); hs=[1,3,7,15]
    years=np.zeros(n,int);wet=np.zeros(n,bool); obs=np.full((n,4),np.nan)
    pred={}
    for key,rr in g.items():
        arr=np.full((n,4),np.nan)
        for r in rr:
            i=ti[r['origem']];j=hs.index(int(r['h']));arr[i,j]=float(r['pred_m']);obs[i,j]=float(r['obs_m']);years[i]=int(r['ano']);wet[i]=r['chuvosa']=='True'
        assert np.isfinite(arr).all();pred[key]=arr
    assert n==1369 and len(set(ts))==n and np.all(np.diff(days)==1)
    assert np.all(np.diff(obs,axis=1)>=-1e-9)
    last=pred[('B_MAX_PERS',-1)][:,0]
    for (model,seed),arr in pred.items():
        assert np.all(np.diff(arr,axis=1)>=-1e-6),model
        for pop,mask in [('wet',wet),('all',np.ones(n,bool))]:
            cc=[]
            for y in sorted(set(years)):
                for j,h in enumerate(hs):
                    ok=(years==y)&mask; mm=metric(arr[ok,j]-obs[ok,j]); cc.append(mm)
                    cells.append(dict(mode=mode,model=model,seed=seed,population=pop,year=int(y),horizon=h,n=int(ok.sum()),**mm))
            allmetrics.append(dict(mode=mode,model=model,seed=seed,population=pop,**{m:float(np.mean([c[m] for c in cc])) for m in ['rmse','mae','bias']}))
            for j,h in enumerate(hs):
                mm=[metric(arr[(years==y)&mask,j]-obs[(years==y)&mask,j]) for y in sorted(set(years))]
                horizons.append(dict(mode=mode,model=model,seed=seed,population=pop,horizon=h,**{m:float(np.mean([c[m] for c in mm])) for m in ['rmse','mae','bias']}))
    for u in [4.0,4.5,5.0]:
        cat=[r for r in catalog if float(r['limiar_m'])==u]
        inside=np.zeros(n,bool);inside_prev=np.zeros(n,bool)
        for e in cat:
            a=date.fromisoformat(e['inicio']).toordinal();b=date.fromisoformat(e['fim']).toordinal()
            inside|=(days>=a)&(days<=b);inside_prev|=(days-1>=a)&(days-1<=b)
        opp=~(inside|inside_prev) # Retrospective onset cohort, never a model input.
        ev=[e for e in cat if e['papel']=='TESTE']
        for j,H in enumerate(hs):
            starts=np.array([date.fromisoformat(e['inicio']).toordinal() for e in ev])
            E=[(e,s) for e,s in zip(ev,starts) if s-H>=days[0] and np.any(opp&(days<s)&(days+H>=s))]
            has_event=np.zeros(n,bool)
            for s in starts:has_event|=(days<s)&(days+H>=s)
            for (model,seed),arr in pred.items():
                # Numerical and daily-window classification use the full matched archive.
                o=obs[:,j]>u;a=arr[:,j]>u
                tp=int((a&o).sum());fp=int((a&~o).sum());fn=int((~a&o).sum());tn=int((~a&~o).sum())
                precision=tp/(tp+fp) if tp+fp else None;recall=tp/(tp+fn) if tp+fn else None
                f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
                window_metrics.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,n=n,tp=tp,fp=fp,fn=fn,tn=tn,precision=precision,recall=recall,f1=f1))
                for region,mask in [('above',o),('below',~o),('near',abs(obs[:,j]-u)<=0.25)]:
                    if mask.any():conditional_errors.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,region=region,n=int(mask.sum()),**metric(arr[mask,j]-obs[mask,j])))
                # Candidate generation uses only the latest level available in the archived input.
                raw=(last<=u)&a
                for policy in ['daily','confirm2','cooldown3','cooldown7']:
                    if policy=='daily':emit=raw.copy()
                    elif policy=='confirm2':
                        emit=raw.copy();emit[0]=False;emit[1:]&=raw[:-1]&(np.diff(days)==1)
                    else:
                        gap=int(policy.replace('cooldown',''));emit=np.zeros(n,bool);last_emit=-100000000
                        for i in range(n):
                            if raw[i] and days[i]-last_emit>=gap:emit[i]=True;last_emit=days[i]
                    # Full-stream transport burden is distinct from retrospective preventive scoring.
                    false_stream=emit&~o
                    operational.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,policy=policy,n_days=n,n_messages=int(emit.sum()),n_window_false=int(false_stream.sum()),messages_per100=100*float(emit.mean()),window_false_per100=100*float(false_stream.mean())))
                    msg=emit&opp
                    leads=[];counts={k:[] for k in range(1,H+1)};spans={k:[] for k in range(1,H+1)}
                    for e,s in E:
                        idx=np.flatnonzero(msg&(days<s)&(days+H>=s))
                        ll=(s-days[idx]).tolist();leads.append(max(ll) if ll else 0)
                        if H==15 and u==4.0:
                            details.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,policy=policy,episode=e['id_episodio'],onset=e['inicio'],lead_days=max(ll) if ll else 0,n_warnings=len(ll),n_warnings_lead3=sum(x>=3 for x in ll),n_warnings_lead7=sum(x>=7 for x in ll),warning_dates='|'.join(ts[i] for i in idx)))
                        for k in counts:
                            dd=days[idx][s-days[idx]>=k];counts[k].append(len(dd));spans[k].append(int(np.ptp(dd)) if len(dd)>0 else -1)
                    f=int((msg&~has_event).sum());a_num=int(msg.sum());ne=len(E)
                    sr=dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,policy=policy,n_opportunities=int(opp.sum()),n_episodes=ne,n_detected=sum(x>0 for x in leads),n_messages=a_num,n_false=f,false_per100=100*f/opp.sum(),onset_precision=(a_num-f)/a_num if a_num else None,lead_median=float(np.median([x for x in leads if x>0])) if any(leads) else None)
                    for k in [1,3,7,15]:sr[f'C{k}']=float(np.mean(np.array(leads)>=k)) if k<=H and ne else None
                    notifications.append(sr)
                    if policy=='daily':
                        ex=[r for r in expected_warn if r['modo']==mode and r['modelo']==model and int(r['semente'])==seed and float(r['limiar_m'])==u and int(r['H'])==H]
                        if len(ex)!=1:raise AssertionError((mode,model,seed,u,H,len(ex)))
                        q=ex[0]
                        for ours,theirs in [('n_opportunities','n_oportunidades_preventivas_validas'),('n_episodes','episodios_elegiveis'),('n_detected','episodios_detectados'),('n_messages','n_alertas_emitidos'),('n_false','n_falsas_emissoes')]:check(f'baseline {mode} {model} {seed} {u} {H} {ours}',sr[ours],q[theirs])
                        for k in [1,3,7,15]:
                            if sr[f'C{k}'] is not None:check(f'coverage {mode} {model} {seed} {u} {H} {k}',sr[f'C{k}'],q[f'C_{k}'])
                        if sr['lead_median'] is not None:check(f'lead {mode} {model} {seed} {u} {H}',sr['lead_median'],q['antecedencia_mediana_dias'])
                    if H==15 and u==4.0:
                        for k in [1,3,7,15]:
                            nn=np.array(counts[k]);span=np.array(spans[k])
                            for p in [0.,0.1,0.25,0.5]:
                                prob=np.where(nn>0,1-np.power(p,nn),0.)
                                reliability.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,policy=policy,min_lead=k,loss_probability=p,expected_coverage=float(prob.mean()) if len(prob) else None,expected_false_per100=(1-p)*sr['false_per100'],n_episodes=ne,n_early_messages=int(nn.sum())))
                            for b in [0,1,2,3,7]:
                                guaranteed=(nn>0)&(span>=b)
                                # Eventwise robust lower bound for any b consecutive removed issuances.
                                blackouts.append(dict(mode=mode,model=model,seed=seed,threshold=u,horizon=H,policy=policy,min_lead=k,blackout_days=b,guaranteed_coverage=float(guaranteed.mean()) if ne else None,n_episodes=ne))
                        if mode=='P1':
                            for i in range(n):
                                if policy=='daily' or model in ['LSTM_F4F2_A_CLIM','RIDGE_R_NP','B_MAX_CLIM']:
                                    emission_rows.append(dict(mode=mode,model=model,seed=seed,issue_date=ts[i],horizon=H,threshold=u,policy=policy,latest_input_level=float(last[i]),predicted_max=float(arr[i,j]),observed_max=float(obs[i,j]),candidate=bool(raw[i]),emitted=bool(emit[i]),retrospective_preventive=bool(opp[i]),onset_within_window=bool(has_event[i])))

fields=['rmse','mae','bias']
ms=aggregate(allmetrics,['mode','model','population'],fields)
for r in ms:
 q=[v for v in expected_metric if v['modo']==r['mode'] and v['modelo']==r['model'] and v['populacao']==('chuvosa' if r['population']=='wet' else 'todas') and v['semente']=='-9']
 assert len(q)==1
 for m,c in [('rmse','obj_rmse_m'),('mae','obj_mae_m'),('bias','obj_vies_m')]:check(f'metric {r["mode"]} {r["model"]} {r["population"]} {m}',r[m],q[0][c])
ss=aggregate(notifications,['mode','model','threshold','horizon','policy'],['n_opportunities','n_episodes','n_detected','n_messages','n_false','false_per100','onset_precision','lead_median','C1','C3','C7','C15'])
rr=aggregate(reliability,['mode','model','threshold','horizon','policy','min_lead','loss_probability'],['expected_coverage','expected_false_per100','n_episodes','n_early_messages'])
bb=aggregate(blackouts,['mode','model','threshold','horizon','policy','min_lead','blackout_days'],['guaranteed_coverage','n_episodes'])
for name,data in [('max_summary.csv',ms),('max_seed_metrics.csv',allmetrics),('max_cells.csv',cells),('max_horizon.csv',aggregate(horizons,['mode','model','population','horizon'],fields)),('window_classification.csv',window_metrics),('conditional_errors.csv',conditional_errors),('service_summary.csv',ss),('service_seed_results.csv',notifications),('episode_warnings.csv',details),('delivery_reliability.csv',rr),('blackout_coverage.csv',bb),('full_stream_burden.csv',aggregate(operational,['mode','model','threshold','horizon','policy'],['n_days','n_messages','n_window_false','messages_per100','window_false_per100'])),('notification_trace.csv',emission_rows),('checks.csv',CHECKS)]:write(name,data)
metadata={'inputs':{str(p.relative_to(SRC)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(SRC.rglob('*')) if p.is_file()},'checks_passed':len(CHECKS),'all_checks_passed':all(x['pass_check'] for x in CHECKS),'scope':'No model fitting. Synthetic transmission scenarios are not measured infrastructure performance. Retrospective onset cohort is distinct from causal candidate generation.','model_labels':MODELS,'evaluation':['confirmation','cooldown','conditional_independent_delivery_erasure','eventwise_consecutive_blackout_guarantee']}
(OUT/'analysis_metadata.json').write_text(json.dumps(metadata,indent=2),encoding='utf8')
print(f'PASS {len(CHECKS)} source checks. Notification summaries {len(ss)}.')
for r in ss:
 if r['mode']=='P1' and r['threshold']==4 and r['horizon']==15 and r['model'] in ['LSTM_F4F2_A_CLIM','RIDGE_R_NP','B_MAX_CLIM','TF25_XREG','TF30_P34_PAST']:
  print(r['model'],r['policy'],*[f'{k}={r[k]:.4f}' for k in ['n_messages','false_per100','C1','C3','C7']])
print('INDEPENDENT ERASURE p .25 DAILY k 1,7')
for r in rr:
 if r['mode']=='P1' and r['policy']=='daily' and r['loss_probability']==.25 and r['min_lead'] in [1,7]:print(r['model'],r['min_lead'],r['expected_coverage'])
