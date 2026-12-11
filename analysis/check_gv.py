"""Read-only independent audit of the Rio Doce downstream evaluation. Standard library only.

Usage: python3 check_gv.py [path/to/JISA_RioDoce_GV]
"""
from collections import Counter, defaultdict
from datetime import date
from calendar import monthrange
from pathlib import Path
from statistics import mean
import csv
import io
import sys
import math

if not __debug__:
    raise RuntimeError("Run Python without -O or -OO to enable assertions.")
here = Path(__file__).resolve().parent
root = Path(sys.argv[1]) if len(sys.argv)>1 else next(p for p in
    (here.parent/'JISA_RioDoce_GV', here/'JISA_RioDoce_GV', here.parent, here)
    if (p/'source_experiment').is_dir())
gv = root/'data/gv'
def read(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f)
def num(t): return date.fromisoformat(t).toordinal()
def iso(t): return date.fromordinal(t).isoformat()
def comparable(x,y):
    if x is None or y=='': return x is None and y==''
    return math.isclose(x,float(y),abs_tol=1e-10)
def check(r,kv):
    for k,v in kv.items():
        assert comparable(v,r[k]), (k,v,r[k],r)
first,last=num('2023-01-01'),num('2026-09-30')
days=set(range(first,last+1))
source= root/'source_gv_hidroweb/csv'
stage=defaultdict(dict)
counts=Counter()
for var in ('Cota','Vazao'):
    path=source/('56850000_'+('Cotas' if var=='Cota' else 'Vazoes')+'.csv')
    content=path.read_text(encoding='cp1252')
    rows=csv.DictReader(io.StringIO(content[content.index('EstacaoCodigo;'):]),delimiter=';')
    values=defaultdict(list)
    for r in rows:
        assert r['EstacaoCodigo']=='56850000'
        day,mo,yr=map(int,r['Data'].split('/'))
        for d in range(1,monthrange(yr,mo)[1]+1):
            time='mean' if r['MediaDiaria']=='1' else (r.get('hora') or r.get('Hora'))
            key=(date(yr,mo,d).toordinal(),int(r['NivelConsistencia']),time)
            c=var+str(d).zfill(2)
            val=r[c].strip().replace(',','.')
            values[key].append((float(val) if val else None,r[c+'Status'].strip()))
    for (t,quality,timing),entries in values.items():
        if len(entries)>1:
            counts['duplicate '+var]+=1
            assert len(set(value for value,status in entries if value is not None))<=1
        if var!='Cota':continue
        for value,status in entries:
            if value is not None and ((quality==1 and status in ('1','')) or (quality==2 and status=='1')):
                stage[quality,timing][t]=value
assert sum(counts.values())==93
print('Duplicate keys by metric',dict(counts))
qc=stage[2,'mean']
raw=stage[1,'mean']
am,pm=stage[1,'07:00'],stage[1,'17:00']
pair={t:max(am[t],pm[t]) for t in am.keys() & pm.keys()}
for r in read(gv/'gv_daily_products.csv'):
    t=num(r['date'])
    if t in days:
        check(r,dict(qc_mean_primary_cm=qc.get(t),raw_mean_secondary_cm=raw.get(t),raw_paired_secondary_cm=pair.get(t)))
for t in map(num,['2024-01-26','2025-01-13','2025-01-14','2026-01-25']):
    print('Observed',iso(t),am[t],pm[t],raw[t])
print('2024 peak sampled',max((v,iso(t)) for t,v in pair.items() if iso(t).startswith('2024')))
catalogue=root/'source_gv_catalogue/data'
for name in ('sources','candidate_and_exclusion_log','evidence_observations','daily_documentary_markers'):
    r=list(read(catalogue/(name+'.csv')))
    print(name,len(r))
    if name=='daily_documentary_markers':print('Positive evidence',[a['date_local'] for a in r if a['urban_impact_documented']=='1'])
anchors={r['event_id']:num(r['first_documented_date']) for r in read(catalogue/'events.csv') if r['category']=='CONFIRMED_FLUVIAL_IMPACT'}
A,B,C,D='QC_daily_mean_2023','RAW_paired_2024_2026','RAW_paired_2023','RAW_daily_mean_2024_2026'
products={A:qc,B:pair,C:pair,D:raw}
horizons=(1,3,7,15)
cohorts={}
for p,g in products.items():
    lo,hi=(first,num('2023-12-31')) if p in (A,C) else (num('2024-01-01'),num('2026-07-31'))
    coverage=set(range(lo,hi+1))
    valid=g.keys() & coverage
    wet={t for t in valid if g[t]>=360}
    onsets=sorted(t for t in wet if t-1 in g and g[t-1]<360)
    print(p,'total',len(coverage),'valid',len(valid),'missing',sorted(map(iso,coverage-valid)))
    print('high dates',sorted(map(iso,wet)))
    for H in horizons:
        current=set(range(lo,hi-H+1))
        complete={t for t in current if valid.issuperset(range(t,t+H+1))}
        opp=complete-wet
        positive={t for t in opp if wet.intersection(range(t+1,t+H+1))}
        pre={s:set(range(s-H,s)) for s in onsets}
        eligible={s:prev & opp for s,prev in pre.items() if days.issuperset(prev) and g.keys()>=prev and prev & opp}
        cohorts[p,H]=(opp,positive,eligible,len(current-complete),len(onsets))
        if H==15:
            print('H15',len(current),'initial',len(current-complete),'incomplete',len(complete & wet),'already high',len(opp),'eligible windows',len(positive),'positive','eligible onsets',[(iso(s),len(v)) for s,v in eligible.items()])
for H in horizons:
    assert cohorts[A,H]==cohorts[C,H] and cohorts[B,H]==cohorts[D,H]
cohort_ids=set()
for r in read(gv/'gv_evaluation_cohorts.csv'):
    cohort_id=(r['mode'],r['product'],int(r['horizon']))
    assert cohort_id not in cohort_ids
    cohort_ids.add(cohort_id)
    opp,positive,eligible,nmiss,ne=cohorts[r['product'],int(r['horizon'])]
    check(r,dict(n_opportunities=len(opp),n_positive_windows=len(positive),n_negative_windows=len(opp-positive),n_incomplete_excluded=nmiss,n_episodes_available=ne,n_full_window_episodes=len(eligible)))
assert cohort_ids=={(mode,p,h) for mode in ('P0','P1') for p,h in cohorts}
print('Verified gv_evaluation_cohorts',len(cohort_ids))
emissions={}
seed_results={}
summaries=defaultdict(list)
docs={}
episodes={}
for mode in ('P0','P1'):
    pred=defaultdict(dict)
    observed={}
    for r in read(root/'source_experiment/dados_individuais'/('F7_PREVISOES_PAREADAS_MAX_'+mode+'.csv')):
        t=num(r['origem'])
        key=r['modelo'],int(r['semente']),int(r['h'])
        assert t not in pred[key]
        pred[key][t]=float(r['pred_m'])
        if key==('B_MAX_PERS',-1,1):observed[t+1]=float(r['obs_m'])
    latest=pred['B_MAX_PERS',-1,1]
    assert all(v==observed[t-1] for t,v in latest.items() if t-1 in observed)
    for (model,seed,H),series in pred.items():
        assert series.keys()==days
        for threshold in (4.,4.5,5.):
            above={t for t,pr in series.items() if pr>threshold}
            for rule in ('level','source_crossing'):
                cand=above if rule=='level' else {t for t in above if latest[t]<=threshold}
                for policy in ('daily','confirm2','cooldown3','cooldown7'):
                    key=(mode,model,seed,H,threshold,rule,policy)
                    if policy=='daily':issued=cand
                    elif policy=='confirm2':issued={t for t in cand if t-1 in cand}
                    else:
                        issued=set()
                        earliest=first
                        for t in sorted(cand):
                            if t>=earliest:
                                issued.add(t)
                                earliest=t+int(policy[-1])
                    if H==15:
                        if mode=='P1':
                            for t in issued:
                                emissions[key+(t,)]=(series[t],latest[t])
                        for case,s in anchors.items():
                            support=days & set(range(s-H,s))
                            dates=sorted(support & issued)
                            docs[key+(case,)]=(dates,len(support),s)
                    for p in products:
                        opp,positive,eligible,_,_=cohorts[p,H]
                        sent=issued & opp
                        tp=len(sent & positive)
                        fp=len(sent-positive)
                        fn=len(positive-sent)
                        tn=len(opp-(positive|sent))
                        leads=[]
                        for s,opps in eligible.items():
                            seq=sorted(issued & opps)
                            if H==15:episodes[key+(p,s)]=seq
                            leads.append((s-seq[0]) if seq else 0)
                        result=dict(n_opportunities=len(opp),tp_windows=tp,fp_windows=fp,fn_windows=fn,tn_windows=tn,
                            n_emitted_eligible=len(sent),n_full_stream_messages=len(issued),precision=tp/len(sent) if sent else None,
                            recall_windows=tp/len(positive) if positive else None,false_per100=100*fp/len(opp),message_per100=100*len(sent)/len(opp),
                            n_episodes=len(leads),n_detected=sum(l>0 for l in leads))
                        for k in horizons:
                            result['C'+str(k)]=sum(l>=k for l in leads)/len(leads) if leads and k<=H else None
                        seed_results[key+(p,)]=result
                        summaries[key[:2]+key[3:]+(p,)].append(result)
def rowkey(r):
    return (r['mode'],r['model'],int(r.get('seed',0)),int(r['horizon']),float(r['upstream_threshold_m']),r['gate'],r['policy'])
for filename,expected in [('gv_seed_window_results',seed_results),('gv_documentary_case_details',docs),('gv_episode_details',episodes),('gv_window_summary',summaries)]:
    checked=set()
    for r in read(gv/(filename+'.csv')):
        key=rowkey(r)
        if filename=='gv_documentary_case_details':
            k=key+(r['event_id'],)
            seq,n,s=expected[k]
            assert r['documentary_anchor']==iso(s) and r['message_dates']=='|'.join(map(iso,seq))
            assert r['full_H_history']==str(n==key[3])
            lead=s-seq[0] if seq else 0
            check(r,dict(n_available_pre_anchor_origins=n,observed_anchor_lead_days=lead,n_pre_anchor_messages=len(seq)))
            for j in horizons:assert int(r['covered_lead'+str(j)])==int(lead>=j)
        elif filename=='gv_episode_details':
            s=num(r['onset'])
            k=key+(r['product'],s)
            seq=expected[k]
            assert r['warning_dates']=='|'.join(map(iso,seq))
            check(r,dict(lead_days=s-seq[0] if seq else 0,n_messages=len(seq)))
        elif filename=='gv_seed_window_results':
            k=key+(r['product'],)
            check(r,expected[k])
        else:
            k=key[:2]+key[3:]+(r['product'],)
            runs=expected[k]
            check(r,{'n_seeds':len(runs)})
            for f in runs[0]:
                values=[q[f] for q in runs if q[f] is not None]
                check(r,{f+suffix:agg(values) if values else None for suffix,agg in [('',mean),('_min',min),('_max',max)]})
        assert k not in checked
        checked.add(k)
    assert checked==expected.keys()
    print('Verified',filename,len(checked))
labels=['LSTM_F4F2_A_CLIM','RIDGE_R_NP','TF25_XREG','TF30_P34_PAST','B_MAX_PERS','B_MAX_CLIM']
for p in [A,B]:
    for policy,u in [('daily',4.),('daily',4.5),('daily',5.),('cooldown7',4.)]:
        if p==A and (policy!='daily' or u!=4.):continue
        for model in labels:
            rows=summaries['P1',model,15,u,'level',policy,p]
            def m(f,scale=1):
                vals=[q[f]*scale for q in rows if q[f]!=None]
                return round(mean(vals),4) if vals else None
            print(p,policy,u,model,'msg/prec/rec/false100/detected/C7',m('n_emitted_eligible'),m('precision',100),m('recall_windows',100),m('false_per100'),m('n_detected'),m('C7',100))
for model in labels:
    for seed in ([11,22,33] if model==labels[0] else [-1]):
        key=('P1',model,seed,15,4.,'level','daily')
        print(model,seed,'documentary first',[(case,iso(seq[0]) if seq else None,s-seq[0] if seq else None) for case in anchors for seq,n,s in [docs[key+(case,)]]])
        print('gauge first',[(iso(k[-1]),iso(seq[0]) if seq else None,k[-1]-seq[0] if seq else None) for k,seq in episodes.items() if k[:7]==key and k[7] in (A,B)])
# The historical association figure uses daily means and has a different quality rule.
city_history=list(read(gv/'gv_daily_products.csv'))
for start,end,series in [('2000-01-01','2018-09-30','qc_mean'),('2018-10-01','2023-12-31','qc_mean'),('2024-01-01','2026-07-31','raw_mean')]:
    a=[(r['date'],r[series+'_cm'],r[series+'_status_label']) for r in city_history if start<=r['date']<=end]
    print('Historical city series',start,end,len(a),dict(Counter(status for d,v,status in a)))
    keep=[date.fromisoformat(d) for d,v,status in a if v and abs(float(v)-360)<=30]
    print('City observations within 30 cm of 360',len(keep),'by water year',dict(Counter(d.year+int(d.month>=10) for d in keep)))


# Check saved emissions and both documentary aggregates directly against
# sequences reconstructed from forecasts. No assumptions about manuscript layout.
checked=set()
for r in read(gv/'gv_notification_emissions.csv'):
    key=rowkey(r)+(num(r['issue_date']),)
    assert key not in checked
    checked.add(key)
    prediction,latest_level=emissions[key]
    check(r,dict(predicted_max_m=prediction,latest_source_level_m=latest_level))
assert checked==emissions.keys()
print('Verified gv_notification_emissions',len(checked))

case_stats=defaultdict(list)
full_by_seed=defaultdict(list)
for key,(seq,n,s) in docs.items():
    lead=s-seq[0] if seq else 0
    metrics=dict(observed_anchor_lead_days=lead,n_available_pre_anchor_origins=n,
                 n_pre_anchor_messages=len(seq))
    metrics.update({'covered_lead'+str(k):int(lead>=k) for k in horizons})
    case_stats[key[:2]+key[3:]+(iso(s),)].append(metrics)
    if n==key[3]:
        full_by_seed[key[:-1]].append(lead)
full_stats=defaultdict(list)
for key,leads in full_by_seed.items():
    metrics={'n_cases':len(leads)}
    metrics.update({'coverage'+str(k):mean(int(lead>=k) for lead in leads) for k in horizons})
    full_stats[key[:2]+key[3:]].append(metrics)
for name,expected in [('gv_documentary_case_summary',case_stats),
                      ('gv_documentary_fullwindow_summary',full_stats)]:
    checked=set()
    for r in read(gv/(name+'.csv')):
        key=rowkey(r)
        key=key[:2]+key[3:]
        if 'event_id' in r:
            key+=(r['event_id'],r['documentary_anchor'])
        assert key not in checked
        checked.add(key)
        results=expected[key]
        assert results
        check(r,{'n_seeds':len(results)})
        for metric in results[0]:
            vals=[a[metric] for a in results]
            check(r,{metric+suffix:f(vals) for suffix,f in [('',mean),('_min',min),('_max',max)]})
    assert checked==expected.keys()
    print('Verified',name,len(checked))
print('All checked downstream CSV values agree with the reconstructed series.')
