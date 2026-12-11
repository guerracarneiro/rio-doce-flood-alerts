"""Link errors to coverage in the upstream replay, using saved predictions only."""
import csv, json, io, statistics
from datetime import date
from math import sqrt
from pathlib import Path
from collections import defaultdict

base = Path(__file__).resolve().parents[1]
H = 15
u = 4.0
def read(f):
    return (base/f).read_text(encoding="utf-8-sig")
def records(f):
    return csv.DictReader(io.StringIO(read(f+'.csv')))
def t(x):
    return date.fromisoformat(x).toordinal()
def rmse(xs):
    return sqrt(statistics.mean(e*e for e in xs))

labels = json.loads(read("data/derived/analysis_metadata.json"))['model_labels']
folder = "source_experiment/dados_individuais/"
pred = defaultdict(dict)
obs = {}
for r in records(folder+'F7_PREVISOES_PAREADAS_MAX_P1'):
    if int(r['h']) != H:
        continue
    j = t(r['origem'])
    key = r['modelo'],r['semente']
    assert j not in pred[key]
    pred[key][j] = float(r['pred_m'])
    assert obs.setdefault(j,float(r['obs_m'])) == float(r['obs_m'])
assert len(obs) == 1369 and all(row.keys() == obs.keys() for row in pred.values())
latest = pred['B_MAX_PERS','-1']
episodes = [(t(r['inicio']),t(r['fim'])) for r in records(folder+'F8_G2_EPISODIOS_CATALOGO')
            if float(r['limiar_m'])==u]
blocked = {j for a,b in episodes for j in range(a,b+2)}
preventive = set(obs)-blocked
onsets = sorted(s for s,_ in episodes if s-H>=min(obs) and s<=max(obs)
                and preventive.intersection(range(s-H,s)))
assert len(onsets)==10 and len(preventive)==1280
archive = {(r['model'],r['seed'],t(r['onset'])): [t(d) for d in r['warning_dates'].split('|') if d]
           for r in records('data/derived/episode_warnings') if r['mode']=='P1'
           and r['policy']=='daily' and float(r['threshold'])==u and int(r['horizon'])==H}
aggregate = defaultdict(list)
for (m,seed),forecast in pred.items():
    err = {j:forecast[j]-obs[j] for j in obs}
    for k in range(1,H+1):
        usable = set()
        opportunities = 0
        covered = 0
        for s in onsets:
            J = {j for j in preventive.intersection(range(s-H,s-k+1)) if latest[j]<=u}
            assert all(obs[j]>u for j in J)
            predicted = {j for j in J if forecast[j]>u}
            via_error = {j for j in J if err[j]>-(obs[j]-u)}
            saved = {j for j in archive[m,seed,s] if s-j>=k}
            assert predicted==via_error==saved
            usable.update(J)
            opportunities += int(bool(J))
            covered += int(bool(predicted))
        aggregate[m,k].append((rmse(err.values()),rmse(err[j] for j in preventive),
                                opportunities,len(usable),rmse(err[j] for j in usable),covered/len(onsets)))
with (base/'analysis'/'matched_accuracy.csv').open('w',newline='',encoding='utf-8') as f:
    writer = csv.writer(f)
    writer.writerow(['model','lead_days','rmse_all15_m','rmse_preventive15_m','episodes_with_opportunity',
                     'unique_timely_issue_dates','rmse_timely15_m','daily_C'])
    for m,label in labels.items():
        for k in range(1,H+1):
            stats = list(map(statistics.mean,zip(*aggregate[m,k])))
            writer.writerow([label,k,*stats])
            if k==7:
                print(label, *[round(x,5) for x in stats])
print('Checked error criterion against archived daily messages for every episode, run and lead.')
