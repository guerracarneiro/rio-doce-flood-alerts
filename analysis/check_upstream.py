"""Audit upstream tables from archived point predictions with the Python standard library.

Run with the root of the supplied JISA_RioDoce_GV repository as first argument.
No fitting, external dependencies, or writes. Original industrial values are not printed.
"""
from collections import defaultdict
import csv
from datetime import date, timedelta
import math
from pathlib import Path
from statistics import fmean as avg, median
import sys

here = Path(__file__).resolve().parent
if len(sys.argv) > 1:
    root = Path(sys.argv[1])
else:
    root = next(p for p in (here / 'JISA_RioDoce_GV', here, here.parent)
                if (p / 'source_experiment').is_dir())
raw = root / 'source_experiment' / 'dados_individuais'
results = root / 'data' / 'derived'
def csvrows(f):
    with f.open(encoding='utf-8-sig', newline='') as fp:
        yield from csv.DictReader(fp)

start = date(2023, 1, 1)
stop = date(2026, 9, 30)
D = range((stop - start).days + 1)
H = (1, 3, 7, 15)
years = (2023, 2024, 2025, 2026)
def num(d):
    return (date.fromisoformat(d) - start).days
def stamp(t):
    return (start + timedelta(days=t)).isoformat()
def yr(t):
    d = start + timedelta(days=t)
    return d.year + (d.month >= 10)
def wet(t):
    return (start + timedelta(days=t)).month in (1,2,3,10,11,12)

PERS, CLIM = 'B_MAX_PERS', 'B_MAX_CLIM'
LC, LN = 'LSTM_F4F2_A_CLIM','LSTM_F4F2_A'
RP, RU = 'RIDGE_R_NP', 'RIDGE_R_U'
meas = defaultdict(lambda: defaultdict(list))
stats = defaultdict(int)
archive = {}
obs = {}
for mode in ('P0','P1'):
    issue = defaultdict(dict)
    for r in csvrows(raw / ('F7_PREVISOES_PAREADAS_MAX_' + mode + '.csv')):
        t, h, y = num(r['origem']), int(r['h']), float(r['obs_m'])
        assert mode == r['modo'] and t in D and h in H
        assert yr(t) == int(r['ano']) and wet(t) == (r['chuvosa'] == 'True')
        assert obs.setdefault((t,h),y) == y
        key = (r['modelo'],int(r['semente']))
        assert (t,h) not in issue[key]
        issue[key][t,h] = float(r['pred_m'])
    assert len(issue)==14 and all(len(rr)==5476 for rr in issue.values())
    archive[mode]=dict(issue)

print('Daily issues',len(D),'wet-season dates by year', [sum(wet(t) and yr(t)==y for t in D) for y in years])
for model in (PERS,'TF25_U','TF30_U','TF30_P34_PAST'):
    assert archive['P1'][model,-1] == archive['P0'][model,-1]
last = archive['P1'][PERS,-1]
assert all(last[t,h]==last[t,1] for t in D for h in H)
daily = {t+1:obs[t,1] for t in D}
for t in D:
    assert daily.setdefault(t-1,last[t,1]) == last[t,1]
for t in D:
    for h in H:
        if t+h in daily:
            assert obs[t,h] == max(daily[t+j] for j in range(1,h+1))
        else:
            assert obs[t,h] < 4.0 and max(daily[t+j] for j in range(1,h+1) if t+j in daily)<=obs[t,h]
singletons = defaultdict(dict)
wet_burden = defaultdict(dict)
coverage_sets = {}
for u in (4.0,4.5,5.0):
    print('Threshold',u)
    cat = [(num(r['inicio']),num(r['fim'])) for r in csvrows(raw / 'F8_G2_EPISODIOS_CATALOGO.csv')
           if float(r['limiar_m'])==u and num(r['fim'])>=-1]
    # Reconstruct runs with at most six intervening subthreshold dates.
    rebuilt = []
    for t in sorted(x for x in daily if daily[x]>u):
        if not rebuilt or t - rebuilt[-1][1] > 7:
            rebuilt.append((t,t))
        else:
            rebuilt[-1] = (rebuilt[-1][0],t)
    assert len(cat)==len(rebuilt)
    for (a,b),(i,j) in zip(cat,rebuilt):
        assert b==j and (a==i or (a<0 and i<=6))
    excluded = {t for a,b in cat for t in range(a,b+2)}
    opp = set(D)-excluded
    onsets = [a for a,b in cat if a>=0]
    print('  in-period onsets',len(onsets),'preventive issue dates',len(opp))
    for h in H:
        positive = {t for t in opp if any(0<a-t<=h for a in onsets)}
        eligible = [a for a in onsets if a>=h and opp.intersection(range(a-h,a))]
        assert positive == {t for t in opp if obs[t,h]>u}
        if h == 15:
            print('  eligible at 15 days',len(eligible),'positive preventive windows',len(positive))
        for mode,issue in archive.items():
            for (m,s),pred in issue.items():
                raw_candidates = {t for t in D if last[t,1] <= u < pred[t,h]}
                policies = {'daily':raw_candidates,
                            'confirm2':raw_candidates & {t+1 for t in raw_candidates}}
                for c in (3,7):
                    allowed=0
                    sent=set()
                    for t in sorted(raw_candidates):
                        if t>=allowed:
                            sent.add(t)
                            allowed=t+c
                    policies['cooldown'+str(c)] = sent
                for policy,sent in policies.items():
                    key = (mode,m,u,h,policy)
                    msg = opp & sent
                    bogus = msg - positive
                    notices = [sorted(msg.intersection(range(a-h,a))) for a in eligible]
                    leads = [a-row[0] for a,row in zip(eligible,notices) if row]
                    record = dict(n_opportunities=len(opp), n_episodes=len(eligible), n_detected=len(leads),
                                  n_messages=len(msg),n_false=len(bogus),false_per100=100*len(bogus)/len(opp),
                                  onset_precision=(1-len(bogus)/len(msg)) if msg else None,
                                  lead_median=median(leads) if leads else None)
                    for k in H:
                        record['C'+str(k)] = sum(l>=k for l in leads)/len(eligible) if k<=h and eligible else None
                    for name,v in record.items():
                        meas[('service_seed_results',*key,s)][name].append(v)
                        meas[('service_summary',*key)][name].append(v)
                    meas[('full_stream_burden',*key)]['n_messages'].append(len(sent))
                    meas[('full_stream_burden',*key)]['n_window_false'].append(sum(obs[t,h]<=u for t in sent))
                    if u!=4 or h!=15:
                        continue
                    if mode=='P1' and m==LC and policy in ('daily','cooldown7'):
                        singletons[policy][s] = sum(len(row)==1 for row in notices)
                        wet_burden[policy][s] = (sum(map(wet,opp)),sum(map(wet,bogus)),len(bogus))
                        for k in (1,7):
                            coverage_sets[policy,s,k] = {a for a,row in zip(eligible,notices) if row and a-row[0]>=k}
                    for k in H:
                        qualified = [[t for t in row if a-t>=k] for a,row in zip(eligible,notices)]
                        for p in (0.,.1,.25,.5):
                            # First-success probabilities summed in chronological order.
                            val=avg(sum(p**i*(1-p) for i in range(len(row))) for row in qualified)
                            dd=meas[('delivery_reliability',*key,k,p)]
                            dd['expected_coverage'].append(val)
                            dd['expected_false_per100'].append((1-p)*100*len(bogus)/len(opp))
                            dd['n_early_messages'].append(sum(map(len,qualified)))
                        for b in (0,1,2,3,7):
                            # Enumerate all outage starts capable of removing the first message.
                            retained=[bool(row) and all(any(t<i or t>=i+b for t in row) for i in range(row[0]-b+1,row[0]+1)) for row in qualified]
                            meas[('blackout_coverage',*key,k,b)]['guaranteed_coverage'].append(avg(retained))
                        if m==LC and k in (1,7) and policy in ('daily','cooldown7'):
                            print('  LSTM C',mode,s,policy,'k',k,'timely counts',list(map(len,qualified)),'N',len(msg),'false',len(bogus))
                    for a,row in zip(eligible,notices):
                        v='|'.join(stamp(t) for t in row)
                        meas[('episode_warnings',*key,s,a)]['warning_dates'].append(v)

for mode,issue in archive.items():
    for (m,s),pred in issue.items():
        for pop in ('all','wet'):
            for y in years:
                for h in H:
                    e=[pred[t,h]-obs[t,h] for t in D if yr(t)==y and (pop=='all' or wet(t))]
                    err={'rmse':math.sqrt(avg(z*z for z in e)), 'mae':avg(map(abs,e)), 'bias':avg(e)}
                    for stat,v in err.items():
                        meas['max_cells',mode,m,s,pop,y,h][stat].append(v)
                        meas['max_summary',mode,m,pop][stat].append(v)
                        meas['max_horizon',mode,m,pop,h][stat].append(v)
                        meas['max_seed_metrics',mode,m,s,pop][stat].append(v)

by_table = {
 'max_summary': 'mode model population',
 'max_cells': 'mode model seed population year horizon',
 'max_horizon': 'mode model population horizon',
 'max_seed_metrics': 'mode model seed population',
}
for table,extra in [('service_summary',''),('service_seed_results','seed'),('full_stream_burden',''),
               ('blackout_coverage','min_lead blackout_days'),('delivery_reliability','min_lead loss_probability'),
               ('episode_warnings','seed onset')]:
    by_table[table]='mode model threshold horizon policy '+extra
def decode(f,v):
    if f in ('threshold','loss_probability'): return float(v)
    if f in ('year','seed','horizon','min_lead','blackout_days'): return int(v)
    if f=='onset': return num(v)
    return v
def value(key,name):
    vals = [v for v in meas[key][name] if v is not None]
    if not vals: return ''
    return vals[0] if isinstance(vals[0],str) else avg(vals)
seen=set()
for table,fields in by_table.items():
    for r in csvrows(results / (table+'.csv')):
        key=(table,)+tuple(decode(f,r[f]) for f in fields.split())
        assert key in meas and key not in seen,key
        seen.add(key)
        for name in meas[key]:
            v=value(key,name)
            if isinstance(v,str):
                assert v==r[name], (key,name)
            else:
                assert math.isclose(float(r[name]),v,rel_tol=0,abs_tol=1e-10),(key,name,v,r[name])
            stats[table]+=1
assert seen==set(meas)
print('Verified',sum(stats.values()),'fields in',len(meas),'rows',dict(stats))

for m in sorted(set(m for m,s in archive['P1'])):
    base = value(('max_summary','P1',PERS,'wet'),'rmse')
    curr=value(('max_summary','P1',m,'wet'),'rmse')
    p0=value(('max_summary','P0',m,'wet'),'rmse')
    yearly=[avg(value(('max_cells','P1',mm,s,'wet',y,h),'rmse') for mm,s in archive['P1'] if mm==m for h in H) for y in years]
    pers=[avg(value(('max_cells','P1',PERS,-1,'wet',y,h),'rmse') for h in H) for y in years]
    loo=[avg(pers[i]-yearly[i] for i in range(4) if i!=exclude) for exclude in range(4)]
    print(m, 'RMSE P1 and P0 %.5f %.5f, reductions vs PERS and P0 %.3f%% %.3f%%, leave-out diffs [%.4f,%.4f]' % (curr,p0,100*(1-curr/base),100*(1-curr/p0),min(loo),max(loo)))
    for pol in ('daily','confirm2','cooldown3','cooldown7'):
        k=('P1',m,4.,15,pol)
        fields=[value(('service_summary',*k),i) for i in ['n_messages','n_false','false_per100','C1','C3','C7','C15']]
        fields.append(value(('full_stream_burden',*k),'n_messages'))
        fields += [value(('delivery_reliability',*k,j,.25),'expected_coverage') for j in (1,7)]
        fields += [value(('blackout_coverage',*k,j,3),'guaranteed_coverage') for j in (1,7)]
        print(' ',pol,'N, false, F, C1,3,7,15, all, R1,7 B1,7',*[round(x,5) for x in fields])
for p in [0.,.25]:
    for budget in (1,2):
        for multiplier in sorted({1.,1-p}, reverse=True):
            choices=[]
            for key in meas:
                if key[0]!='delivery_reliability' or key[1]!='P1' or key[-2:]!=(7,p): continue
                burden=value(('service_summary',*key[1:6]),'false_per100')*multiplier
                if burden<=budget:
                    choices.append((value(key,'expected_coverage'),key[2],key[5],burden))
            print('k=7 p=',p,'limit',budget,'multiplier',multiplier,'best',max(choices))


for s in (11,22,33):
    for k in (1,7):
        assert coverage_sets['daily',s,k] == coverage_sets['cooldown7',s,k]
print('LSTM C at 4m for 15 days, one daily slot of minimum lead')
for policy in ('daily','cooldown7'):
    print(policy, 'single-message episodes by seed', singletons[policy])
    cases = wet_burden[policy].values()
    assert all(wet_false==all_false for _,wet_false,all_false in cases)
    print(policy,'wet opportunities by seed, wet false, annual false',wet_burden[policy],
          'wet false/100',avg(100*bad/total for total,bad,_ in cases))
