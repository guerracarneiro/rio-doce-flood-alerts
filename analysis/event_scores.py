"""Descriptive checks on the supplied scores and messages. Python >=3.9.
No training, new forecasts, policy simulation or threshold search.
Compute ranks for a common upper bound on false notifications. All candidate
tests use strict exceedance. A tied score on a negative date costs one unit.
"""
import csv, io, json, math
from collections import defaultdict, Counter
from datetime import date
from statistics import mean, median
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

if not __debug__:
    raise RuntimeError("Enable assertions before running this script.")
root=Path(__file__).resolve().parents[1]
here=root/"analysis"
def read(f):
    return (root/f).read_text(encoding="utf-8-sig")
def rows(f):
    return csv.DictReader(io.StringIO(read(f+".csv")))
def save(f,data):
    with (here/(f+".csv")).open("w",encoding="utf8",newline="") as out:
        w=csv.DictWriter(out,fieldnames=data[0])
        w.writeheader()
        w.writerows(data)
def tab(f, seq):
    (root/"tables"/(f+".tex")).write_text("".join(" & ".join(map(str,x))+r" \\"+"\n" for x in seq),encoding="utf8")
def day(v):
    return date.fromisoformat(v).toordinal()
def rho(a,b):
    def ranks(x):
        return [(1+sum(t<v for t in x)+sum(t<=v for t in x))/2 for v in x]
    x,y=ranks(a),ranks(b)
    m=(len(x)+1)/2
    return sum((i-m)*(j-m) for i,j in zip(x,y))/math.sqrt(sum((i-m)**2 for i in x)*sum((j-m)**2 for j in y))
H,u,k=15,4.,7
A="source_experiment/dados_individuais/"
D="data/derived/"
labels=json.loads(read(D+"analysis_metadata.json"))["model_labels"]
wet={(r["mode"],labels[r["model"]]):r for r in rows(D+"max_summary") if r["population"]=="wet"}
daily={(r["mode"],labels[r["model"]],r["seed"]):r for r in rows(D+"service_seed_results")
       if float(r["threshold"])==u and int(r["horizon"])==H and r["policy"]=="daily"}
ew=defaultdict(dict)
for r in rows(D+"episode_warnings"):
    if float(r["threshold"])==u and int(r["horizon"])==H:
        ew[r["mode"],labels[r["model"]],r["seed"],r["policy"]][day(r["onset"])]=[
            day(t) for t in r["warning_dates"].split("|") if t]
epi=[(day(r["inicio"]),day(r["fim"])) for r in rows(A+"F8_G2_EPISODIOS_CATALOGO") if float(r["limiar_m"])==u]
excluded={t for a,b in epi for t in range(a,b+2)}
margins=[]
profiles=[]
limits=[]
sequences=defaultdict(list)
for mode in ("P0","P1"):
    pred=defaultdict(dict)
    obs={}
    for r in rows(A+"F7_PREVISOES_PAREADAS_MAX_"+mode):
        if int(r["h"])!=H: continue
        t=day(r["origem"])
        name,seed=labels[r["modelo"]],r["semente"]
        pred[name,seed][t]=float(r["pred_m"])
        assert obs.setdefault(t,float(r["obs_m"]))==float(r["obs_m"])
    last=pred["Persistence","-1"]
    T=set(obs)-excluded
    S=sorted(s for s,_ in epi if min(obs)+H<=s<=max(obs) and T.intersection(range(s-H,s)))
    negative={t for t in T if not any(t<s<=t+H for s,_ in epi) and last[t]<=u}
    J={s:{t for t in T.intersection(range(s-H,s-k+1)) if last[t]<=u} for s in S}
    informative=set.union(*J.values())
    assert len(T)==1280 and len(S)==10 and len(informative)==73 and all(J.values())
    assert [sum(date.fromordinal(s).year+int(date.fromordinal(s).month>=10)==y for s in S)
            for y in range(2023,2027)]==[1,3,1,5]
    for (model,seed),y in pred.items():
        key=mode,model,seed
        truth=daily[key]
        false=[y[t] for t in negative]
        assert sum(v>u for v in false)==int(truth["n_false"])
        assert sum(last[t]<=u<y[t] for t in T)==int(truth["n_messages"])
        err={t:y[t]-obs[t] for t in obs}
        candidates={t for t in y if last[t]<=u<y[t]}
        incidence=[]
        ordered=sorted(false,reverse=True)
        if mode=="P1":
            for limit in (39,45):
                pivot=ordered[limit]
                count=sum(f>pivot for f in false)
                assert count<=limit
                if model in ("Ridge U","Ridge P"): assert count==limit
                if model=="Climatology": assert count==32
                limits.append(dict(model=model,seed=seed,limit=limit,used=count,
                                   covered=sum(any(y[t]>pivot for t in J[ss]) for ss in S)))
        daily_dates=ew[key+("daily",)]
        cd=ew[key+("cooldown7",)]
        for i,s in enumerate(S,1):
            best=max(y[t] for t in J[s])
            cost=sum(f>=best for f in false)
            # Count at strict exceedance by the minimal budget of each event.
            for limit in (39,45):
                assert (best>ordered[limit])==(cost<=limit)
            if cost>0: assert ordered[cost-1]>=best
            if cost<len(ordered): assert ordered[cost]<best
            timely=[t for t in daily_dates[s] if s-t>=k]
            assert set(timely)==J[s].intersection(candidates)
            assert (best>u)==bool(timely)
            assert (not timely) or cost<=int(truth["n_false"])
            first=min(daily_dates[s],default=None)
            quiet=first is not None and not candidates.intersection(range(first-6,first))
            kept=first is not None and first in cd[s]
            assert not quiet or kept
            incidence.append(dict(mode=mode,model=model,seed=seed,episode="E"+str(i),
                opportunity_count=len(J[s]),margin_m=best-u,min_false=cost,
                daily_first_lead=s-first if first else "",cd7_first_lead=s-min(cd[s]) if cd[s] else "",
                quiet6=int(quiet) if first else "",first_kept=int(kept) if first else ""))
        margins.extend(incidence)
        assert math.isclose(mean(x["margin_m"]>0 for x in incidence),float(truth["C7"]))
        sequences[mode,model].append(incidence)
        profiles.append(dict(mode=mode,model=model,seed=seed,
            rmse15=math.sqrt(mean(e*e for e in err.values())),bias15=mean(err.values()),
            bias73=mean(err[t] for t in informative),N=int(truth["n_messages"]),F=float(truth["false_per100"]),
            C1=float(truth["C1"]),C7=float(truth["C7"]),wet_bias=float(wet[mode,model]["bias"]),
            median_margin=median(x["margin_m"] for x in incidence),
            detected=sum(x["first_kept"]!="" for x in incidence),
            quiet6=sum(x["quiet6"]==1 for x in incidence),kept=sum(x["first_kept"]==1 for x in incidence)))
save("episode_margins",margins)
save("false_budget_check",limits)
save("run_summary",profiles)
def stat(mode,m,c):
    return mean(x[c] for x in profiles if x["mode"]==mode and x["model"]==m)
def cap(m,b):
    return mean(mean(x["min_false"]<=b for x in row) for row in sequences["P1",m])
all_names=list(labels.values())
ranks=[]
for names in (all_names,[s for s in all_names if s!="Climatology"]):
    for v in ("N","F","rmse15","wet_bias","bias15"):
        vals=lambda a:[stat("P1",m,a) for m in names]
        ranks.append(dict(configurations=len(names),variable=v,rho_C7=rho(vals(v),vals("C7"))))
save("rank_correlations",ranks)
save("false_budget_steps",[dict(model=m,max_false=b,F_limit=100*b/len(T),C7=cap(m,b))
    for m in all_names for b in sorted({0, len(negative)}|{x["min_false"] for seq in sequences["P1",m] for x in seq})])
print("Negative dates",len(negative))
print("Rank correlations",[(i["configurations"],i["variable"],round(i["rho_C7"],4)) for i in ranks])
for m in all_names:
    print(m, 'bias73', round(stat("P1",m,"bias73"),4), 'coverage at 0,12,25,38,39,45,51,64,128:',
          [round(100*cap(m,b),1) for b in (0,12,25,38,39,45,51,64,128)])
for p in profiles:
    if p["model"] in ("LSTM C","Climatology"):
        print(*[round(x,4) if type(x)==float else x for x in p.values()])
for m in ("Ridge P","Ridge U","Climatology"):
    seq=sequences["P1",m][0]
    print(m,[(round(x["margin_m"],3),x["min_false"],x["daily_first_lead"],x["cd7_first_lead"]) for x in seq])


# Seven-day conditional errors, two common workload limits, and individual margins.
def digits(v):
    return "$%+.3f$"%v
def pct(v):
    return str((Decimal(str(v))*100).quantize(Decimal("0.1"),rounding=ROUND_HALF_UP))
with (here/"window_scores.csv").open() as f:
    rows0=list(csv.reader(f))[1:]
scores={r[0]:r for r in rows0}
assert all(len(r)==8 for r in rows0)
tab("notification_scores",[[m,*scores[m][1:],pct(cap(m,39)),pct(cap(m,45))] for m in all_names])

rdata=[]
for i in range(10):
    pair=[sequences["P1",m][0][i] for m in ("Ridge U","Ridge P")]
    row=["E"+str(i+1),pair[0]["opportunity_count"]]
    for v in pair:
        row+=[digits(v["margin_m"]),str(v["min_false"]),v["daily_first_lead"] or "Miss"]
    rdata.append(row)
tab("ridge_margins",rdata)
# Ensure the timeline illustration and its caption match the underlying dates.
timeline=ew["P1","LSTM C","11","daily"]
s=S[2]
assert len(J[s])==9
assert sorted([s-t for t in timeline[s] if s-t>=7])==[8,9,10,11]
assert [s-t for t in ew["P1","LSTM C","11","cooldown7"][s] if s-t>=7]==[11]
assert all(sum(x["quiet6"]==1 for x in e)==n for e,n in
           zip(sorted(sequences["P1","LSTM C"],key=lambda a:int(a[0]["seed"])),[8,8,7]))
from publication_figures import write_budget
write_budget(here/"false_budget_steps.csv", root/"figures"/"budget.tex")

# Join the forecast error summaries by label and keep the input tables separate.
with (here/"error_components.csv").open() as f:
    parts=list(csv.reader(f))[1:]
assert len(parts)==10
tab("errors",[line+[digits(stat("P1",line[0],v)) for v in ("bias15","bias73","median_margin")] for line in parts])
for r in scores.values():
    assert math.isclose(float(r[3]),stat("P1",r[0],"N"),abs_tol=.005)
for m in all_names:
    for limit in (39,45):
        assert math.isclose(cap(m,limit),mean(r["covered"]/10 for r in limits if r["model"]==m and r["limit"]==limit))
seeds=[]
with (here/"outage_by_run.csv").open() as f:
    reliability={(r["seed"],r["policy"]):float(r["R_p025"]) for r in csv.DictReader(f)
           if r["lead_days"]=="1" and r["model"]=="LSTM_F4F2_A_CLIM"}
for seed in ("11","22","33"):
    row=[seed]
    for mode in ("P0","P1"):
        data,=[r for r in profiles if r["mode"]==mode and r["model"]=="LSTM C" and r["seed"]==seed]
        row.extend([digits(data["bias73"]),round(10*data["C7"])])
    for pol in ("daily","cooldown7"):
        g,=[r for r in rows(D+"service_seed_results") if r["mode"]=="P1" and
          r["model"]=="LSTM_F4F2_A_CLIM" and r["policy"]==pol and r["seed"]==seed and
          int(r["horizon"])==H and float(r["threshold"])==u]
        row.append(int(g["n_messages"]))
    row.extend(pct(reliability[seed,pol]) for pol in ("daily","cooldown7"))
    seeds.append(row)
assert sum(r[5] for r in seeds)==176 and sum(r[6] for r in seeds)==63
tab("seeds",seeds)
print("All 20 budget cells and three LSTM runs independently checked.")
