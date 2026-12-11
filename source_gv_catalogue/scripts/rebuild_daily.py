#!/usr/bin/env python3
"""Rebuild documentary daily markers. Unknown evidence is never coded as zero.
This script neither downloads gauge data nor evaluates/optimizes forecasts.
"""
from pathlib import Path
from datetime import date,timedelta
import csv,json
ROOT=Path(__file__).resolve().parents[1]

def dump(path, rows):
    with path.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

def main():
    obj=json.loads((ROOT/'data/catalogue.json').read_text(encoding='utf-8'))
    start,end=date.fromisoformat(obj['start']),date.fromisoformat(obj['end'])
    source_ids={s['source_id'] for s in obj['sources']}
    event_ids={e['event_id'] for e in obj['events']}
    assert len(source_ids)==len(obj['sources']) and len(event_ids)==len(obj['events'])
    lookup={}
    for e in obj['evidence']:
        for sid in e['source_ids'].split(';'): assert sid in source_ids,(e['evidence_id'],sid)
        if e['event_id']: assert e['event_id'] in event_ids
        assert start<=date.fromisoformat(e['date'])<=end
        lookup.setdefault(e['date'],[]).append(e)
    rows=[]
    for n in range((end-start).days+1):
        d=start+timedelta(days=n); ds=d.isoformat(); evidence=lookup.get(ds,[])
        positive=[e for e in evidence if e['layer']=='urban_impact' and e['status']=='CONFIRMED']
        ambiguous=[e for e in evidence if e['layer']=='urban_impact' and e['status'].startswith('UNRESOLVED')]
        gauge=[e for e in evidence if e['layer']=='gauge' and e['status']=='ABOVE_REFERENCE_REPORTED']
        below=[e for e in evidence if e['layer']=='gauge' and e['status']=='BELOW_REFERENCE_AT_TIME']
        anchors=[e['event_id'] for e in obj['events'] if e['category']=='CONFIRMED_FLUVIAL_IMPACT' and e['reported_onset_date']==ds]
        rows.append(dict(date_local=ds,urban_impact_documented=1 if positive else '',
            urban_evidence_status='CONFIRMED' if positive else ('UNRESOLVED' if ambiguous else 'UNKNOWN'),
            gauge_exceedance_documented=1 if gauge else '',gauge_below_at_reported_time=1 if below else '',
            warning_reported=1 if any(e['layer']=='warning' for e in evidence) else '',
            other_hazard_reported=1 if any(e['layer']=='other_hazard' for e in evidence) else '',
            onset_anchor_event_ids=';'.join(anchors),
            evidence_ids=';'.join(e['evidence_id'] for e in evidence),
            source_ids=';'.join(sorted({sid for e in evidence for sid in e['source_ids'].split(';')})),
            notes=' | '.join(e['note'] for e in evidence if e['note'])))
    assert len(rows)==1369
    assert sum(r['urban_impact_documented']==1 for r in rows)==5
    assert not any(r['urban_impact_documented']==0 for r in rows)
    assert sum(bool(r['onset_anchor_event_ids']) for r in rows)==3
    dump(ROOT/'data/daily_documentary_markers.csv',rows)
    checks=dict(calendar_days=len(rows),confirmed_documentary_clusters=3,
        documented_urban_impact_days=sum(r['urban_impact_documented']==1 for r in rows),
        urban_negative_days=0,uncertain_impact_days=sum(r['urban_evidence_status']=='UNRESOLVED' for r in rows),
        interpretation='Documentary markers, not a complete occurrence series. Blank indicators are unknown, not negative.',
        model_predictions_used_for_curation=False,thresholds_optimized=False,performance_metrics_calculated=False)
    (ROOT/'data/checks.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(checks,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
