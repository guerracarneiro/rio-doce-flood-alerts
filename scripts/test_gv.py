#!/usr/bin/env python3
"""Independent spot and algebraic checks of downstream verification.
No model fitting and no re-estimation of thresholds.
"""
from __future__ import annotations
import csv, io, json, sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
from evaluate_gv import notify
OUT=ROOT/'data/gv'; tests=[]
def check(name,value,expected):
    ok=bool(np.isclose(value,expected,atol=1e-9,rtol=0)) if isinstance(value,(int,float,np.number)) else value==expected
    if not ok: raise AssertionError((name,value,expected))
    tests.append({'test':name,'passed':True})
d=pd.read_csv(OUT/'gv_daily_products.csv',parse_dates=['date']).set_index('date')
# Directly read the source monthly row, independently of the normalization loop.
b=(ROOT/'source_gv_hidroweb/csv/56850000_Cotas.csv').read_text(encoding='cp1252'); head=b.index('EstacaoCodigo;')
source=list(csv.DictReader(io.StringIO(b[head:]),delimiter=';'))
for mm,dd,qa,mean,time,expected in [('01/01/2023',8,'2','1','',371.),('01/01/2023',27,'2','1','',382.),('01/01/2025',13,'1','0','17:00',356.),('01/01/2025',14,'1','0','07:00',376.),('01/01/2026',25,'1','0','07:00',366.),('01/01/2024',26,'1','0','07:00',358.)]:
    rr=[x for x in source if x['Data']==mm and x['NivelConsistencia']==qa and x['MediaDiaria']==mean and x['hora']==time]
    check('one source row',len(rr),1)
    check(f'source value {mm} {dd} {qa} {time}',float(rr[0][f'Cota{dd:02}'].replace(',','.')),expected)
    date=pd.to_datetime(mm,dayfirst=True).replace(day=dd)
    col=('qc_mean_cm' if qa=='2' else 'raw_'+time[:2]+'_cm')
    check('normalized sample equals supplied row',float(d.at[date,col]),expected)
check('no QC after 2023',int(d.loc['2024-01-01':,'qc_mean_primary_cm'].notna().sum()),0)
check('no raw values after July 2026',int(d.loc['2026-08-01':,'raw_paired_secondary_cm'].notna().sum()),0)
check('QC 2023 coverage',int(d.loc['2023','qc_mean_primary_cm'].notna().sum()),365)
check('raw 2024 coverage',int(d.loc['2024','raw_paired_secondary_cm'].notna().sum()),365)
check('Jan13 2025 sampled max below reference',d.at[pd.Timestamp('2025-01-13'),'raw_paired_secondary_cm']<360,True)
check('Jan14 2025 sampled max above reference',d.at[pd.Timestamp('2025-01-14'),'raw_paired_secondary_cm']>=360,True)
# Exhaustive notification behavior checks on short binary sequences.
from itertools import product
for aa in product([False,True],repeat=7):
    a=np.array(aa);days=np.arange(7)
    for pol in ['daily','confirm2','cooldown3','cooldown7']:
        b=notify(a,days,pol)
        check('policy suppresses only',bool(np.all(~b|a)),True)
        if pol=='confirm2':check('confirmation reference',b.tolist(),[False]+[aa[i] and aa[i-1] for i in range(1,7)])
        if pol.startswith('cooldown'):
            dates=days[b];check('cooldown spacing',bool(np.all(np.diff(dates)>=int(pol[-1]))),True)
# Independent row-wise recomputation of all daily P1 H15 source-level comparisons.
f=pd.read_csv(ROOT/'source_experiment/dados_individuais/F7_PREVISOES_PAREADAS_MAX_P1.csv',parse_dates=['origem'],low_memory=False)
r=pd.read_csv(OUT/'gv_seed_window_results.csv')
from datetime import date, timedelta
for product_name,col,lo,hi in [('QC_daily_mean_2023','qc_mean_primary_cm','2023-01-01','2023-12-31'),('RAW_paired_2024_2026','raw_paired_secondary_cm','2024-01-01','2026-07-31')]:
    values={x.date().toordinal():float(v) for x,v in d[col].items()}
    lod=date.fromisoformat(lo).toordinal();hid=date.fromisoformat(hi).toordinal()
    known={}
    for t in sorted(f.origem.unique()):
        td=pd.Timestamp(t).date().toordinal()
        if td<lod or td+15>hid:continue
        seq=[values.get(td+k,float('nan')) for k in range(16)]
        if any(not np.isfinite(x) for x in seq) or seq[0]>=360:continue
        known[td]=any(x>=360 for x in seq[1:])
    for (model,seed),g in f[f.h==15].groupby(['modelo','semente']):
        gg=[(x.origem.date().toordinal(),x.pred_m) for x in g.itertuples()]
        for threshold in [4.,4.5,5.]:
            counts=np.zeros(4,int)
            for td,pred in gg:
                if td not in known:continue
                target=known[td];warning=pred>threshold
                counts[0 if warning and target else 1 if warning else 2 if target else 3]+=1
            q=r[(r['mode']=='P1')&(r.model==model)&(r.seed==seed)&(r.horizon==15)&(r.upstream_threshold_m==threshold)&(r.gate=='level')&(r.policy=='daily')&(r['product']==product_name)].iloc[0]
            for ix,k in enumerate(['tp_windows','fp_windows','fn_windows','tn_windows']):check(f'independent {product_name} {model} {seed} {threshold} {k}',int(q[k]),int(counts[ix]))
# Invariance of labels across predictors and policies and seed aggregation.
s=pd.read_csv(OUT/'gv_window_summary.csv')
keys=['mode','model','horizon','upstream_threshold_m','gate','policy','product']
fields=['false_per100','n_detected','precision','recall_windows','C1','C3','C7','C15']
g=r.groupby(keys)[fields].mean().sort_index()
ss=s.set_index(keys).sort_index()
check('identical aggregated keys',list(g.index),list(ss.index))
for field in fields:
    for ev,got in zip(g[field].to_numpy(),ss[field].to_numpy()):
        if pd.isna(ev):check('undefined remains undefined',bool(pd.isna(got)),True)
        else:check(f'seed mean {field}',float(got),float(ev))
report={'passed':len(tests),'failed':0,'scope':'Normalization spot checks, complete-window counts, causal policy invariants, all seed aggregations. Not sensor validation or measured delivery reliability.'}
(OUT/'verification_report.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
