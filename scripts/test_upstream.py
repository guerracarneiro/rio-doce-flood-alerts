#!/usr/bin/env python3
"""Independent checks of the delivery formulas and generated evaluation tables."""
from pathlib import Path
import csv, json, itertools, math
import numpy as np
R=Path(__file__).resolve().parents[1]; D=R/'data'/'derived'
def read(name):
    with (D/name).open(newline='',encoding='utf8') as f: return list(csv.DictReader(f))
checks=[]
def test(name, condition):
    assert bool(condition),name
    checks.append(name)
# Erasure formula verified by exhaustive enumeration, not a second implementation of exponentiation.
for n in range(9):
 for p in [0.,.1,.25,.5,1.]:
  total=0.
  for bits in itertools.product([0,1],repeat=n):
   q=np.prod([(1-p) if b else p for b in bits])
   if any(bits):total+=q
  expected=1-p**n if n else 0.
  test(f'exact-erasure-n{n}-p{p}',abs(total-expected)<1e-11)
# Burst guarantee checked against every interval of b consecutive integer dates.
for n in range(1,5):
 for dates in itertools.combinations(range(8),n):
  for b in range(5):
   guaranteed=all(any(not(a<=d<a+b) for d in dates) for a in range(-5,10))
   formula=(max(dates)-min(dates)>=b)
   test(f'burst-{dates}-{b}',guaranteed==formula)
# Numeric invariants on every generated model/policy/delivery scenario.
sr=read('service_summary.csv')
idx={(r['mode'],r['model'],r['threshold'],r['horizon'],r['policy']):r for r in sr}
for r in sr:
 key=(r['mode'],r['model'],r['threshold'],r['horizon'])
 test(f'false<=messages-{key}-{r["policy"]}',float(r['n_false'])<=float(r['n_messages'])+1e-9)
 c=[float(r[f'C{k}']) for k in [1,3,7,15] if r[f'C{k}']!='']
 test(f'coverage-monotone-{key}-{r["policy"]}',all(x+1e-9>=y for x,y in zip(c,c[1:])))
 if r['policy']!='daily':
  b=idx[(*key,'daily')]
  test(f'suppression-count-{key}-{r["policy"]}',float(r['n_messages'])<=float(b['n_messages'])+1e-9)
  for k in [1,3,7,15]:
   if r[f'C{k}']!='':test(f'suppression-coverage-{key}-{r["policy"]}-{k}',float(r[f'C{k}'])<=float(b[f'C{k}'])+1e-9)
for r in read('delivery_reliability.csv'):
 b=idx[(r['mode'],r['model'],r['threshold'],r['horizon'],r['policy'])]
 test(f'delivery-upper-{len(checks)}',float(r['expected_coverage'])<=float(b['C'+r['min_lead']])+1e-9)
 if float(r['loss_probability'])==0:test(f'zero-loss-{len(checks)}',abs(float(r['expected_coverage'])-float(b['C'+r['min_lead']]))<1e-9)
# A completely simulated message sequence must not use evaluation labels in its serialized payload.
tr=read('notification_trace.csv')
msgs=[]
from datetime import date,timedelta
import hashlib
for r in tr:
 if r['model']!='LSTM_F4F2_A_CLIM' or r['seed']!='11' or r['policy']!='cooldown7' or r['emitted']!='True':continue
 t=date.fromisoformat(r['issue_date']); identity='|'.join([r['issue_date'],r['model'],r['seed'],r['policy'],r['threshold']])
 msgs.append(dict(notification_id=hashlib.sha256(identity.encode()).hexdigest()[:20],issue_date=t.isoformat(),input_cutoff=(t-timedelta(days=1)).isoformat(),target_start=(t+timedelta(days=1)).isoformat(),target_end=(t+timedelta(days=15)).isoformat(),study_point='CENIBRA source series',spatial_scope='source monitoring point only',prediction_m=float(r['predicted_max']),threshold_m=float(r['threshold']),threshold_basis='analytical study threshold',model=r['model'],seed=int(r['seed']),notification_policy=r['policy'],intended_use='indicator for expert review'))
for m in msgs:
 test(f'payload-no-outcome-{m["notification_id"]}',not any('observed' in k or 'episode' in k or 'preventive' in k for k in m))
with (D/'example_notifications.jsonl').open('w') as f:
 for m in msgs:f.write(json.dumps(m)+'\n')
# Monte Carlo verification of one conditional delivery scenario.
e=read('episode_warnings.csv'); e=[r for r in e if r['mode']=='P1' and r['model']=='LSTM_F4F2_A_CLIM' and r['policy']=='daily']
rng=np.random.default_rng(20261116); simulations=50000
for k in [1,7]:
 simulated=[];exact=[]
 for r in e:
  n=int(r['n_warnings'] if k==1 else r['n_warnings_lead7'])
  empirical=float((rng.random((simulations,n))>=.25).any(axis=1).mean()) if n else 0.
  simulated.append(empirical);exact.append(1-.25**n if n else 0.)
 test(f'monte-carlo-k{k}',abs(np.mean(simulated)-np.mean(exact))<.003)
(R/'data'/'derived'/'test_report.json').write_text(json.dumps({'passed':len(checks),'failed':0,'source_check_count':json.loads((D/'analysis_metadata.json').read_text())['checks_passed'],'verification':'exhaustive erasure and blackout formula checks, suppression invariants, source reconstruction, and 50,000-trial conditional delivery checks','simulation_seed':20261116,'example_notification_count':len(msgs)},indent=2))
print(f'PASS {len(checks)} notification and analytical checks. {len(msgs)} example notifications.')
