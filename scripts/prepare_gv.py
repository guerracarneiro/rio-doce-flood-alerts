#!/usr/bin/env python3
"""Normalize the supplied ANA/HidroWeb monthly-wide export without imputation.

Monthly row metadata are retained. CotaDD columns are expanded into actual
calendar dates. The monthly Maxima field is NOT assigned to individual dates.
Consistency classes and daily means / instantaneous readings are never mixed.
Raw values with unspecified status remain marked as such, not upgraded to real.
"""
from __future__ import annotations
import calendar, csv, hashlib, io, json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'source_gv_hidroweb'/'csv'; OUT=ROOT/'data/gv'; OUT.mkdir(parents=True,exist_ok=True)

def read_export(path: Path):
    text=path.read_text(encoding='cp1252')
    head=text.index('EstacaoCodigo;')
    frame=pd.read_csv(io.StringIO(text[head:]),sep=';',dtype=str,keep_default_na=False)
    frame.columns=[x.strip() for x in frame.columns]
    if 'Hora' in frame.columns: frame=frame.rename(columns={'Hora':'hora'})
    return frame,text[:head]

def number(s):
    return float(str(s).replace(',','.')) if str(s).strip() else np.nan

checks=[]
def ck(name,condition):
    assert bool(condition),name
    checks.append({'test':name,'passed':True})

all_values=[]; all_monthly=[]; duplicates=[]; conflict=[]; invalid=[]
for var,prefix,unit,file in [('stage','Cota','cm','56850000_Cotas.csv'),('discharge','Vazao','m3/s','56850000_Vazoes.csv')]:
    frame,pre=read_export(SRC/file)
    (OUT/f'{var}_export_header.txt').write_text(pre,encoding='utf-8')
    ck(f'{var} station',set(frame.EstacaoCodigo)=={'56850000'})
    ck(f'{var} consistency values',set(frame.NivelConsistencia)<={'1','2'})
    for ri,row in frame.iterrows():
        month=pd.to_datetime(row['Data'],format='%d/%m/%Y')
        nday=calendar.monthrange(month.year,month.month)[1]
        monthly={'variable':var,'source_row':ri+1,'month':month.date().isoformat(),'consistency':int(row.NivelConsistencia),'daily_mean':int(row.MediaDiaria),'reading_time':row.hora,'monthly_max':number(row.Maxima),'monthly_max_day':row.DiaMaxima,'monthly_mean':number(row.Media),'monthly_min':number(row.Minima),'monthly_status_max':row.MaximaStatus,'source_file':file}
        all_monthly.append(monthly)
        for dd in range(1,32):
            value=number(row[f'{prefix}{dd:02d}']); status=row[f'{prefix}{dd:02d}Status'].strip()
            if dd>nday:
                if np.isfinite(value): invalid.append({'variable':var,'source_row':ri+1,'month':str(month.date()),'day':dd,'value':value})
                continue
            all_values.append({'variable':var,'date':month.replace(day=dd).date().isoformat(),'consistency':int(row.NivelConsistencia),'daily_mean':int(row.MediaDiaria),'reading_time':row.hora,'value':value,'unit':unit,'status_original':status,'status_label':{'':'unspecified','0':'blank','1':'real','2':'estimated','3':'doubtful','4':'dry_gauge'}.get(status,'other'),'source_row':ri+1,'source_file':file})
raw=pd.DataFrame(all_values)
# Reconcile duplicate monthly rows only when finite values agree. Never average a conflict.
keys=['variable','date','consistency','daily_mean','reading_time']
dup_mask=raw.duplicated(keys,keep=False)
base=raw.loc[~dup_mask].copy()
base['n_source_records']=1
base['source_rows']=base.source_row.astype(str)
normalized=[]
for key,grp in raw.loc[dup_mask].groupby(keys,sort=True,dropna=False):
    vals=sorted(set(grp.value.dropna().tolist()))
    duplicates.append(dict(zip(keys,key))|{'n_records':len(grp),'source_rows':'|'.join(grp.source_row.astype(str)),'n_distinct_values':len(vals),'conflict':len(vals)>1})
    r=grp.iloc[0].to_dict();r['n_source_records']=len(grp);r['source_rows']='|'.join(grp.source_row.astype(str))
    if len(vals)>1:
        conflict.append(dict(zip(keys,key))|{'values':'|'.join(str(x) for x in vals),'source_rows':r['source_rows']})
        r['value']=np.nan;r['status_label']='duplicate_conflict';r['status_original']='CONFLICT'
    elif vals:
        r['value']=vals[0]
        finite=grp[grp.value.notna()]
        ss=sorted(set(finite.status_original));r['status_original']='|'.join(ss)
        r['status_label']=finite.iloc[0].status_label if len(ss)==1 else 'multiple_statuses'
    normalized.append(r)
df=pd.concat([base,pd.DataFrame(normalized)],ignore_index=True).sort_values(keys)
ck('unique normalized observation keys',not df.duplicated(keys).any())
ck('no populated impossible dates',len(invalid)==0)
df.to_csv(OUT/'gv_observations_long.csv',index=False)
pd.DataFrame(all_monthly).to_csv(OUT/'gv_monthly_metadata.csv',index=False)
pd.DataFrame(duplicates).to_csv(OUT/'duplicate_observation_audit.csv',index=False)
pd.DataFrame(conflict,columns=keys+['values','source_rows']).to_csv(OUT/'conflicting_observations.csv',index=False)
start=min(pd.to_datetime(df.date));end=max(pd.to_datetime(df.date)); calendar_end=max(end,pd.Timestamp('2026-09-30'))
cal=pd.DataFrame({'date':pd.date_range(start,calendar_end,freq='D').strftime('%Y-%m-%d')})
stage=df[df.variable=='stage'].copy()
for q,label in [(1,'raw'),(2,'qc')]:
    means=stage[(stage.consistency==q)&(stage.daily_mean==1)].copy()
    ck(f'{label} daily mean unique',not means.duplicated('date').any())
    means=means[['date','value','status_original','status_label']].rename(columns={'value':f'{label}_mean_cm','status_original':f'{label}_mean_status','status_label':f'{label}_mean_status_label'})
    cal=cal.merge(means,on='date',how='left',validate='one_to_one')
    for time,short in [('07:00','07'),('17:00','17')]:
        r=stage[(stage.consistency==q)&(stage.daily_mean==0)&(stage.reading_time==time)][['date','value','status_original']].rename(columns={'value':f'{label}_{short}_cm','status_original':f'{label}_{short}_status'})
        ck(f'{label} {time} unique',not r.duplicated('date').any())
        cal=cal.merge(r,on='date',how='left',validate='one_to_one')
    # Preserve unspecified raw statuses; exclude explicitly non-observed flags.
    for short in ['07','17']:
        v=f'{label}_{short}_cm'; s=f'{label}_{short}_status'
        cal[f'{label}_{short}_usable']=cal[v].notna()&~cal[s].isin(['0','2','3','4','CONFLICT'])
    cal[f'{label}_paired_usable']=cal[f'{label}_07_usable']&cal[f'{label}_17_usable']
    cal[f'{label}_sampled_max_cm']=cal[[f'{label}_07_cm',f'{label}_17_cm']].max(axis=1).where(cal[f'{label}_paired_usable'])
    cal[f'{label}_sampled_mean_cm']=cal[[f'{label}_07_cm',f'{label}_17_cm']].mean(axis=1).where(cal[f'{label}_paired_usable'])
    cal[f'{label}_n_available_readings']=cal[[f'{label}_07_cm',f'{label}_17_cm']].notna().sum(axis=1)
    cal[f'{label}_mean_usable']=cal[f'{label}_mean_cm'].notna()&~cal[f'{label}_mean_status'].isin(['0','2','3','4','CONFLICT'])
# Conservative primary Q2 requires explicit real status.
cal['qc_mean_primary_cm']=cal.qc_mean_cm.where(cal.qc_mean_status=='1')
cal['raw_mean_secondary_cm']=cal.raw_mean_cm.where(cal.raw_mean_usable)
cal['raw_paired_secondary_cm']=cal.raw_sampled_max_cm
cal['documentary_impact_status']='not_reviewed_outside_window'
markers=pd.read_csv(ROOT/'source_gv_catalogue/data/daily_documentary_markers.csv')
cal.to_csv(OUT/'gv_daily_products.csv',index=False)
# Cohorts never merge raw with quality-controlled records.
coverage=[]
for y,g in cal.groupby(cal.date.str[:4]):
    for name,column in [('qc_mean','qc_mean_primary_cm'),('raw_mean','raw_mean_secondary_cm'),('raw_paired_max','raw_paired_secondary_cm')]:
        vals=g[column]; dates=g.loc[vals.notna(),'date']
        coverage.append({'year':int(y),'product':name,'n_calendar_days':len(g),'n_values':int(vals.notna().sum()),'first':dates.min() if len(dates) else '', 'last':dates.max() if len(dates) else '', 'n_at_or_above_360':int((vals>=360).sum())})
pd.DataFrame(coverage).to_csv(OUT/'gv_coverage_by_year.csv',index=False)
# Estimate nothing from the daily mean about unobserved intraday peaks.
qc=cal[cal.qc_mean_primary_cm.notna()];rawpaired=cal[cal.raw_paired_secondary_cm.notna()]
summary={'stage_export_rows':int(sum(x['variable']=='stage' for x in all_monthly)), 'discharge_export_rows':int(sum(x['variable']=='discharge' for x in all_monthly)), 'source_zip_sha256':hashlib.sha256((ROOT/'source_gv_hidroweb/original_download.zip').read_bytes()).hexdigest(), 'quality_controlled_mean_first':qc.date.min(),'quality_controlled_mean_last':qc.date.max(),'raw_paired_max_last':rawpaired.date.max(),'conflicting_keys':len(conflict),'duplicate_keys':len(duplicates),'impossible_populated_dates':len(invalid),'station':'56850000','stage_original_unit':'cm','primary_qc_rule':'NivelConsistencia=2, MediaDiaria=1, CotaDDStatus=1','raw_rule':'Only secondary. Both 07:00 and 17:00 present. Exclude explicit 0,2,3,4 or conflicts. Preserve blank status as unspecified.','time_basis':'Local calendar dates and recorded 07:00/17:00. No inferred subdaily sampling.','checks_passed':len(checks)}
(OUT/'preprocessing_report.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
(OUT/'preprocessing_checks.json').write_text(json.dumps(checks,indent=2),encoding='utf-8')
print(json.dumps(summary,indent=2))
print(pd.DataFrame(coverage).query('year>=2023').to_string(index=False))
