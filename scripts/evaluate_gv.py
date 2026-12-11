#!/usr/bin/env python3
"""Fixed-prediction downstream verification, with no fitting or threshold selection.

Primary destination product is quality-controlled daily MEAN (real-status only).
Raw paired-reading MAX is separate, exploratory, and not an intraday maximum.
Documentary anchors supply positive cases only, never fabricated negative labels.
"""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'data/gv'; OUT.mkdir(exist_ok=True)
MODELS={'B_MAX_PERS':'Persistence','B_MAX_CLIM':'Climatology','RIDGE_R_U':'Ridge U','RIDGE_R_NP':'Ridge P','LSTM_F4F2_A_CLIM':'LSTM C','LSTM_F4F2_A':'LSTM N','TF25_U':'TF2.5 U','TF25_XREG':'TF2.5 XReg','TF30_U':'TF3 U','TF30_P34_PAST':'TF3 P'}
POLICIES=['daily','confirm2','cooldown3','cooldown7']
THRESHOLDS=[4.,4.5,5.]
CHECKS=[]

def ck(name,test):
    assert bool(test),name
    CHECKS.append({'test':name,'passed':True})

def notify(a:np.ndarray,days:np.ndarray,policy:str)->np.ndarray:
    a=np.asarray(a,bool)
    if policy=='daily': return a.copy()
    if policy=='confirm2': return np.r_[False,a[1:]&a[:-1]&(np.diff(days)==1)]
    c=int(policy.replace('cooldown','')); b=np.zeros(len(a),bool); last=-10**9
    for i in range(len(a)):
        if a[i] and days[i]-last>=c: b[i]=True;last=days[i]
    return b

def events(v:pd.Series,product:str):
    """Consecutive >=360-cm days. Missing days never count as recovery."""
    vv=v.sort_index();pos=vv.ge(360); out=[];current=[]
    for t,high in pos.items():
        if high: current.append(t)
        elif current:
            out.append(current);current=[]
    if current: out.append(current)
    rr=[]
    for j,dd in enumerate(out):
        start,end=dd[0],dd[-1];prev=start-pd.Timedelta(days=1);nxt=end+pd.Timedelta(days=1)
        pre=vv.get(prev,np.nan);post=vv.get(nxt,np.nan)
        rr.append({'product':product,'episode':f'{product}-{j+1:03}','start':str(start.date()),'end':str(end.date()),'n_days':len(dd),'max_product_cm':float(vv.loc[dd].max()),'onset_verified':bool(np.isfinite(pre) and pre<360),'end_verified':bool(np.isfinite(post) and post<360)})
    return rr

def aggregate(df,keys,fields):
    rows=[]
    for key,g in df.groupby(keys,dropna=False,sort=True):
        if not isinstance(key,tuple): key=(key,)
        r=dict(zip(keys,key));r['n_seeds']=len(g)
        for f in fields:
            a=pd.to_numeric(g[f],errors='coerce');r[f]=float(a.mean()) if a.notna().any() else np.nan
            r[f+'_min']=float(a.min()) if a.notna().any() else np.nan
            r[f+'_max']=float(a.max()) if a.notna().any() else np.nan
        rows.append(r)
    return pd.DataFrame(rows)

def main():
    daily=pd.read_csv(OUT/'gv_daily_products.csv',parse_dates=['date']).set_index('date')
    definitions=[('QC_daily_mean_2023','qc_mean_primary_cm','2023-01-01','2023-12-31'),('RAW_paired_2024_2026','raw_paired_secondary_cm','2024-01-01','2026-07-31'),('RAW_paired_2023','raw_paired_secondary_cm','2023-01-01','2023-12-31'),('RAW_daily_mean_2024_2026','raw_mean_secondary_cm','2024-01-01','2026-07-31')]
    # Full product traces include prior days, ensuring a cohort boundary is not a fabricated onset.
    catalogs={p:events(daily[col],p) for p,col,lo,hi in definitions}
    catrows=[]
    for p,col,lo,hi in definitions:
        for e in catalogs[p]:
            if lo<=e['start']<=hi:catrows.append(e)
    pd.DataFrame(catrows).to_csv(OUT/'gv_hydrometric_episodes.csv',index=False)
    doc=pd.read_csv(ROOT/'source_gv_catalogue/data/events.csv').query("category=='CONFIRMED_FLUVIAL_IMPACT'")
    windows=[]; scores=[]; event_details=[]; doc_details=[]; messages=[]
    for mode in ['P0','P1']:
        f=pd.read_csv(ROOT/f'source_experiment/dados_individuais/F7_PREVISOES_PAREADAS_MAX_{mode}.csv',parse_dates=['origem'],low_memory=False)
        idx=pd.DatetimeIndex(sorted(f.origem.unique())); days=(idx-pd.Timestamp('1970-01-01')).days.to_numpy()
        ck(f'{mode} issuance count',len(idx)==1369)
        ck(f'{mode} daily chronology',np.all(np.diff(days)==1))
        latest=f[(f.modelo=='B_MAX_PERS')&(f.h==1)].set_index('origem').pred_m.reindex(idx).to_numpy()
        cohort={}
        for p,col,lo,hi in definitions:
            v=daily[col]
            for H in [1,3,7,15]:
                current=v.reindex(idx).to_numpy()
                future=np.column_stack([v.reindex(idx+pd.Timedelta(days=k)).to_numpy() for k in range(1,H+1)])
                complete=np.isfinite(current)&np.isfinite(future).all(axis=1)
                period=(idx>=lo)&((idx+pd.Timedelta(days=H))<=hi)
                # Retrospective scoring cohort, never passed to notification generation.
                opp=complete&period&(current<360)
                label=(future>=360).any(axis=1)
                episode_candidates=[e for e in catalogs[p] if lo<=e['start']<=hi and e['onset_verified']]
                eligible=[]
                for e in episode_candidates:
                    s=pd.Timestamp(e['start']); sd=(s-pd.Timestamp('1970-01-01')).days
                    cov=(days>=sd-H)&(days<sd)
                    # Full window of archived emissions and observed destination days required.
                    full=s-pd.Timedelta(days=H)>=idx[0] and cov.sum()==H
                    observed_before=v.reindex(pd.date_range(s-pd.Timedelta(days=H),s,freq='D')).notna().all()
                    if full and observed_before and np.any(cov&opp): eligible.append(e)
                cohort[(p,H)]=(opp,label,eligible)
                windows.append({'mode':mode,'product':p,'horizon':H,'n_opportunities':int(opp.sum()),'n_positive_windows':int((opp&label).sum()),'n_negative_windows':int((opp&~label).sum()),'n_incomplete_excluded':int((period&~complete).sum()),'n_episodes_available':len(episode_candidates),'n_full_window_episodes':len(eligible)})
        for (model,seed),gg in f.groupby(['modelo','semente']):
            pred=gg.pivot(index='origem',columns='h',values='pred_m').reindex(idx)
            for H in [1,3,7,15]:
                ph=pred[H].to_numpy(); ck(f'{mode} {model} {seed} H{H} finite',np.isfinite(ph).all())
                for u in THRESHOLDS:
                    for gate in ['level','source_crossing']:
                        candidate=(ph>u)
                        if gate=='source_crossing':candidate&=(latest<=u)
                        for policy in POLICIES:
                            emit=notify(candidate,days,policy)
                            ck(f'{mode} {model} {seed} {H} {u} {gate} {policy} suppression',np.all(~emit|candidate))
                            meta={'mode':mode,'model':model,'seed':int(seed),'horizon':H,'upstream_threshold_m':u,'gate':gate,'policy':policy}
                            if H==15 and mode=='P1':
                                for j in np.flatnonzero(emit):messages.append(meta|{'issue_date':str(idx[j].date()),'predicted_max_m':float(ph[j]),'latest_source_level_m':float(latest[j])})
                            for p,col,lo,hi in definitions:
                                opp,label,ee=cohort[(p,H)]; mask=emit&opp
                                tp=int((mask&label).sum()); fp=int((mask&~label).sum()); fn=int((opp&~emit&label).sum());tn=int((opp&~emit&~label).sum())
                                n=int(opp.sum());det=[]
                                for e in ee:
                                    sd=(pd.Timestamp(e['start'])-pd.Timestamp('1970-01-01')).days
                                    jj=np.flatnonzero(mask&(days>=sd-H)&(days<sd))
                                    lead=int(sd-days[jj[0]]) if len(jj) else 0
                                    det.append(lead)
                                    if H==15:event_details.append(meta|{'product':p,'episode':e['episode'],'onset':e['start'],'lead_days':lead,'n_messages':len(jj),'warning_dates':'|'.join(str(idx[j].date()) for j in jj)})
                                ne=len(det)
                                r=meta|{'product':p,'n_opportunities':n,'tp_windows':tp,'fp_windows':fp,'fn_windows':fn,'tn_windows':tn,'n_emitted_eligible':tp+fp,'n_full_stream_messages':int(emit.sum()),'precision':tp/(tp+fp) if tp+fp else np.nan,'recall_windows':tp/(tp+fn) if tp+fn else np.nan,'false_per100':100*fp/n if n else np.nan,'message_per100':100*(tp+fp)/n if n else np.nan,'n_episodes':ne,'n_detected':int(sum(x>0 for x in det))}
                                for k in [1,3,7,15]:r[f'C{k}']=float(np.mean(np.array(det)>=k)) if ne and k<=H else np.nan
                                ck(f'confusion {len(scores)}',tp+fp+fn+tn==n)
                                scores.append(r)
                            if H==15:
                                for _,e in doc.iterrows():
                                    s=pd.Timestamp(e.first_documented_date);sd=(s-pd.Timestamp('1970-01-01')).days
                                    jj=np.flatnonzero(emit&(days>=sd-H)&(days<sd))
                                    available=int(((days>=sd-H)&(days<sd)).sum())
                                    ll=(sd-days[jj]).tolist()
                                    r=meta|{'event_id':e.event_id,'documentary_anchor':e.first_documented_date,'anchor_semantics':'first_documented_impact_date_not_exact_physical_onset','n_available_pre_anchor_origins':available,'full_H_history':available==H,'observed_anchor_lead_days':max(ll) if ll else 0,'n_pre_anchor_messages':len(jj),'message_dates':'|'.join(str(idx[j].date()) for j in jj)}
                                    for k in [1,3,7,15]:r[f'covered_lead{k}']=int(any(x>=k for x in ll))
                                    doc_details.append(r)
    s=pd.DataFrame(scores); s.to_csv(OUT/'gv_seed_window_results.csv',index=False)
    metrics=['n_opportunities','tp_windows','fp_windows','fn_windows','tn_windows','n_emitted_eligible','n_full_stream_messages','precision','recall_windows','false_per100','message_per100','n_episodes','n_detected','C1','C3','C7','C15']
    keys=['mode','model','horizon','upstream_threshold_m','gate','policy','product']
    summary=aggregate(s,keys,metrics);summary.to_csv(OUT/'gv_window_summary.csv',index=False)
    ed=pd.DataFrame(event_details);ed.to_csv(OUT/'gv_episode_details.csv',index=False)
    dd=pd.DataFrame(doc_details);dd.to_csv(OUT/'gv_documentary_case_details.csv',index=False)
    ds=aggregate(dd,['mode','model','horizon','upstream_threshold_m','gate','policy','event_id','documentary_anchor'],['observed_anchor_lead_days','n_available_pre_anchor_origins','n_pre_anchor_messages','covered_lead1','covered_lead3','covered_lead7','covered_lead15'])
    ds.to_csv(OUT/'gv_documentary_case_summary.csv',index=False)
    pd.DataFrame(windows).to_csv(OUT/'gv_evaluation_cohorts.csv',index=False)
    pd.DataFrame(messages).to_csv(OUT/'gv_notification_emissions.csv',index=False)
    # Documentary aggregate deliberately limited to the two cases with a full H-day archive.
    de=dd[dd.full_H_history].copy()
    de=de.groupby(['mode','model','seed','horizon','upstream_threshold_m','gate','policy'],as_index=False).agg(n_cases=('event_id','size'),coverage1=('covered_lead1','mean'),coverage3=('covered_lead3','mean'),coverage7=('covered_lead7','mean'),coverage15=('covered_lead15','mean'))
    aggregate(de,['mode','model','horizon','upstream_threshold_m','gate','policy'],['n_cases','coverage1','coverage3','coverage7','coverage15']).to_csv(OUT/'gv_documentary_fullwindow_summary.csv',index=False)
    # Invariance checks across predictor thresholds, gates and policies.
    for _,g in summary.groupby(['mode','product','horizon']):
        ck('identical cohort denominator',g.n_opportunities.nunique()==1)
        ck('identical event denominator',g.n_episodes.nunique()==1)
    for _,r in summary.iterrows():
        c=[r[f'C{k}'] for k in [1,3,7,15] if np.isfinite(r[f'C{k}'])]
        ck('monotone lead coverage',np.all(np.diff(c)<=1e-12))
    report={'checks_passed':len(CHECKS),'all_checks_passed':True,'n_summary_rows':len(summary),'n_documentary_case_rows':len(ds),'thresholds_m':THRESHOLDS,'destination_reference_cm':360,'operator':'>= at GV, > for source predictor','no_threshold_selection':True,'no_city_labels_in_candidate_generation':True,'no_impact_negative_labels':True,'no_F1_optimization_or_reporting':True,'primary_product':'QC_daily_mean_2023','secondary_product':'RAW_paired_2024_2026','primary_gate':'level','sensitivity_gate':'source_crossing','documentary_fullH_cases':2,'left_censored_documentary_cases':1}
    (OUT/'urban_analysis_report.json').write_text(json.dumps(report,indent=2))
    (OUT/'urban_analysis_checks.json').write_text(json.dumps(CHECKS,indent=2))
    print(json.dumps(report,indent=2))
    sel=summary.query("mode=='P1' and horizon==15 and upstream_threshold_m==4 and gate=='level' and policy=='daily' and product in ['QC_daily_mean_2023','RAW_paired_2024_2026']")
    print(sel[['product','model','n_opportunities','tp_windows','fp_windows','precision','recall_windows','false_per100','n_episodes','C1','C3','C7']].to_string(index=False))
    print('\nDOCUMENTARY LEADS DAILY SOURCE4')
    print(ds.query("mode=='P1' and upstream_threshold_m==4 and gate=='level' and policy=='daily'")[['model','event_id','observed_anchor_lead_days','n_pre_anchor_messages','covered_lead7']].to_string(index=False))

if __name__=='__main__':main()
