"""Build the numerical tables for main.tex from the supplied repository, offline.
Run with Python 3.9+ and no third-party packages. This script does not fit models.
The additional single-outage calculation is checked by explicit day-by-day replay.
"""
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date
from math import isclose
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tables'
OUT.mkdir(exist_ok=True)
def read(path):
    return (ROOT / path).read_bytes()
def rows(name):
    subfolder = 'gv' if name.startswith('gv_') else 'derived'
    return list(csv.DictReader(io.StringIO(read('data/'+subfolder+'/'+name+'.csv').decode('utf-8-sig'))))
def table(name, data):
    lines = [' & '.join(map(str, group)) + r' \\' for group in data]
    (OUT / (name+'.tex')).write_text('\n'.join(lines)+'\n', encoding='utf-8')
def save(name, data):
    with (ROOT/'analysis'/name).open('w', encoding='utf-8', newline='') as f:
        w=csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
def index(name, fields, **filters):
    output={}
    for r in rows(name):
        if all(r[key] == value for key, value in filters.items()):
            k=tuple(r[f] for f in fields.split())
            assert k not in output
            output[k]=r
    return output
def f(a, n=2):
    return ('%.*f' % (n, float(a))) if a!='' else 'NA'
def pct(a):
    return f(100*float(a),1) if a!='' else 'NA'
def day(s):
    return date.fromisoformat(s).toordinal()
def eq(x,y):
    assert isclose(float(x),float(y),abs_tol=1e-10), (x,y)

labels=json.loads(read('data/derived/analysis_metadata.json'))['model_labels']
lstm='LSTM_F4F2_A_CLIM'
ridge='RIDGE_R_NP'
clim='B_MAX_CLIM'
featured=[lstm,ridge,clim]
policy_names={'daily':'Daily','confirm2':'Confirm-2','cooldown3':'CD-3','cooldown7':'CD-7'}
main=dict(threshold='4.0',horizon='15')
service=index('service_summary','mode model policy',**main)
full=index('full_stream_burden','mode model policy',**main)
forecast=index('max_summary','mode model',population='wet')
wc=defaultdict(list)
for r in rows('window_classification'):
    if r['mode']=='P1' and all(r[k]==v for k,v in main.items()):
        assert int(r['n'])==1369
        wc[r['model']].append(r)
# Recompute the confusion matrix from the archived individual forecast and target.
counts=defaultdict(Counter)
squared=defaultdict(list)
paired=read('source_experiment/dados_individuais/F7_PREVISOES_PAREADAS_MAX_P1.csv')
for x in csv.DictReader(io.StringIO(paired.decode('utf-8-sig'))):
    if x['h']=='15':
        squared[x['modelo'],x['semente']].append((float(x['pred_m'])-float(x['obs_m']))**2)
        counts[x['modelo'],x['semente']][float(x['pred_m'])>4,float(x['obs_m'])>4]+=1
for m in labels:
    for x in wc[m]:
        cm=counts[m,x['seed']]
        tp,fp,fn,tn=[cm[a,b] for a,b in [(True,True),(True,False),(False,True),(False,False)]]
        assert [tp,fp,fn,tn]==[int(x[j]) for j in ('tp','fp','fn','tn')]
        eq(tp/(tp+fp),x['precision'])
        eq(tp/(tp+fn),x['recall'])
accuracy=[]
window_scores=[]
for m,title in labels.items():
    p0,p1=[forecast[u,m] for u in ['P0','P1']]
    s0,s1=[service[u,m,'daily'] for u in ['P0','P1']]
    precision,recall=[mean(float(r[k]) for r in wc[m]) for k in ['precision','recall']]
    rmse15=mean(mean(a)**0.5 for (model,_),a in squared.items() if model==m)
    accuracy.append([title,f(p0['rmse'],3),f(p1['rmse'],3),f(p1['mae'],3),
                     '$%+.3f$'%float(p1['bias']),f(rmse15,3)])
    window_scores.append([title,pct(precision),pct(recall),f(s1['n_messages']),
                          f(s1['false_per100']),pct(s1['C1']),pct(s1['C7']),pct(s0['C7'])])
save("error_components.csv",[dict(zip(("model","P0_RMSE","P1_RMSE","P1_MAE","P1_bias","P1_RMSE15"),line)) for line in accuracy])
save("window_scores.csv",[dict(zip(("model","precision","recall","N","F","C1","C7","C7fixed"),line)) for line in window_scores])
policies=[]
for m in featured:
    for key,title in policy_names.items():
        s=service['P1',m,key]
        policies.append([labels[m] if key=='daily' else '',title,f(full['P1',m,key]['n_messages']),
                         f(s['n_messages']),f(s['n_false']),f(s['false_per100']),pct(s['C1']),pct(s['C7'])])
table('policies',policies)

# Every episode has its own set of timely message dates. Empty sets stay in the score.
traces=defaultdict(list)
for r in rows('episode_warnings'):
    if r['mode']=='P1' and r['model'] in featured and r['policy'] in ('daily','cooldown7'):
        assert r['threshold']=='4.0' and r['horizon']=='15'
        traces[r['model'],r['policy'],r['seed']].append(r)
example=defaultdict(dict)
for policy in ('daily','cooldown7'):
    for event in traces[lstm,policy,'11']:
        onset=event['onset']
        leads=sorted([day(onset)-day(t) for t in event['warning_dates'].split('|') if t],reverse=True)
        result='Miss' if not leads else 'Yes' if max(leads)-min(leads)>=3 else 'No'
        example[onset][policy]=(', '.join(map(str, leads)) or 'None',result)
examples=[]
for i,s0 in enumerate(sorted(example),start=1):
    line=example[s0]
    title=f'E{i}'
    examples.append([title]+[line[p][i] for i in (0,1) for p in ('daily','cooldown7')])
assert len(examples)==10
table('replay',examples)
start,end=day('2023-01-01'),day('2026-09-30')
loss=index('delivery_reliability','model policy min_lead',mode='P1',loss_probability='0.25',**main)
burst=index('blackout_coverage','model policy min_lead',mode='P1',blackout_days='3',**main)
scores=defaultdict(list)
outage=[]
for (model,policy,seed),events in traces.items():
    assert len(events)==len({e['onset'] for e in events})==10
    for k in [1,7]:
        timely=[]
        for e in events:
            dates=[day(s) for s in e['warning_dates'].split('|') if s]
            assert all(1<=day(e['onset'])-t<=15 for t in dates)
            timely.append([t for t in dates if day(e['onset'])-t>=k])
        nonempty=[ts for ts in timely if ts]
        n=len(events)
        c=len(nonempty)/n
        r=sum(1-0.25**len(ts) for ts in nonempty)/n
        length=3
        b=sum(max(ts)-min(ts)>=length for ts in nonempty)/n
        # A start in [last - length + 1, first] can erase every timely message.
        vulnerable=[(max(ts)-length+1,min(ts)) for ts in nonempty if max(ts)-min(ts)<length]
        max_hit=max(sum(lo<=s<=hi for lo,hi in vulnerable) for s in range(start,end-length+2))
        w=(len(nonempty)-max_hit)/n
        # Independent enumeration using all actual message dates, including misses.
        direct=min(sum(any(t<s or t>=s+length for t in ts) for ts in timely)/n
                   for s in range(start,end-length+2))
        eq(w,direct)
        assert b<=w<=c
        scores[model,policy,k].append((c,r,b,w))
        outage.append(dict(model=model,policy=policy,seed=seed,lead_days=k,episodes=n,
                           covered=len(nonempty),robust=sum(max(ts)-min(ts)>=length for ts in nonempty),
                           max_episodes_lost_together=max_hit,C=c,R_p025=r,B_3days=b,W_3days=w))
assert len(outage)==20
save('outage_by_run.csv',outage)
delivery=[]
for m in featured:
    for policy in ['daily','cooldown7']:
        cols=[]
        for k in [1,7]:
            c,r,b,w=map(mean,zip(*scores[m,policy,k]))
            eq(c,service['P1',m,policy]['C'+str(k)])
            eq(r,loss[m,policy,str(k)]['expected_coverage'])
            eq(b,burst[m,policy,str(k)]['guaranteed_coverage'])
            cols.extend(map(pct,[r,b,w]))
        delivery.append([labels[m] if policy=='daily' else '',policy_names[policy]]+cols)
table('delivery',delivery)

qc='QC_daily_mean_2023'
raw='RAW_paired_2024_2026'
city=index('gv_window_summary','model product upstream_threshold_m',mode='P1',gate='level',
           policy='daily',horizon='15')
gauge=[]
for m,title in labels.items():
    cells=[]
    for product in [qc,raw]:
        g=city[m,product,'4.0']
        cells.extend([pct(g['precision']),pct(g['recall_windows']),f(g['false_per100']),
                      f(g['n_detected'],2).rstrip('0').rstrip('.')+'/'+f(g['n_episodes'],0),pct(g['C7'])])
    gauge.append([title]+cells)
table('city',gauge)
cases=defaultdict(list)
for r in rows('gv_documentary_case_details'):
    if (r['mode'],r['policy'],r['gate'],r['upstream_threshold_m'],r['horizon'])==('P1','daily','level','4.0','15'):
        ds=[day(s) for s in r['message_dates'].split('|') if s]
        lead=day(r['documentary_anchor'])-min(ds) if ds else 0
        eq(lead,r['observed_anchor_lead_days'])
        cases[r['model'],r['event_id']].append(lead)
def lead_text(xs):
    assert xs
    vals=sorted(set(xs))
    if vals==[0]:return 'None'
    if len(vals)==1:return vals[0]
    assert 0 not in vals
    return str(min(vals))+' to '+str(max(vals))
table('impacts',[[title]+[lead_text(cases[m,'GV-F0'+str(i)]) for i in [1,2,3]] for m,title in labels.items()])
sensitivity=[]
for m in featured+['TF25_XREG','TF30_P34_PAST','B_MAX_PERS']:
    for u in ['4.0','4.5','5.0']:
        x=city[m,raw,u]
        sensitivity.append([labels[m] if u=='4.0' else '',u,f(x['n_emitted_eligible']),
               pct(x['precision']),pct(x['recall_windows']),f(x['false_per100']),f(x['n_detected']),pct(x['C7'])])
table('sensitivity',sensitivity)
print('Verified',len(outage),'outage scenarios. Built six base tables. Run event_scores.py to finish the comparison.')
