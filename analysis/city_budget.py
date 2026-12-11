"""Compare daily persistence and each LSTM C run at the same city false-alarm budget.

Run python3 analysis/city_budget.py [repository_path]. The city gauge defines
negative windows. Documented impacts have their own issue-date histories.
"""
import argparse
import csv
import json
from collections import defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path


PAPER = Path(__file__).resolve().parents[1]
PERSISTENCE = 'B_MAX_PERS'
CLIMATOLOGY = 'B_MAX_CLIM'
LSTM = 'LSTM_F4F2_A_CLIM'
FIXED_TRIGGER = 4.0


def rows(path):
    with path.open(encoding='utf-8-sig', newline='') as handle:
        yield from csv.DictReader(handle)


def day(value):
    return date.fromisoformat(value).toordinal()


def iso(value):
    return date.fromordinal(value).isoformat()


def write_csv(path, records):
    with path.open('w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def read_scores(root, horizon):
    scores = defaultdict(dict)
    path = root / 'source_experiment/dados_individuais/F7_PREVISOES_PAREADAS_MAX_P1.csv'
    for row in rows(path):
        if row['modelo'] in (PERSISTENCE, LSTM, CLIMATOLOGY) and int(row['h']) == horizon:
            run = scores[row['modelo'], int(row['semente'])]
            t = day(row['origem'])
            if t in run:
                raise ValueError(f"Duplicate forecast on {row['origem']}")
            run[t] = float(row['pred_m'])
    return scores


def city_windows(levels, horizon, reference):
    labels = {}
    onsets = []
    for t, level in sorted(levels.items()):
        if level < reference:
            if all(d in levels for d in range(t + 1, t + horizon + 1)):
                labels[t] = any(levels[d] >= reference for d in range(t + 1, t + horizon + 1))
        elif t - 1 in levels and levels[t - 1] < reference:
            if all(d in levels for d in range(t - horizon, t)) and any(d in labels for d in range(t - horizon, t)):
                onsets.append(t)
    return labels, onsets


def budget_trigger(series, negative, budget):
    ranked = sorted((series[t] for t in negative), reverse=True)
    trigger = ranked[budget]
    if not sum(v > trigger for v in ranked) <= budget < sum(v >= trigger for v in ranked):
        raise ValueError('The ranked trigger does not bracket the false-alarm budget')
    return trigger


def lead_range(leads):
    available = sorted(v for v in leads if v != '')
    if not available:
        return 'None'
    if len(available) == len(leads):
        return str(available[0]) if available[0] == available[-1] else f'{available[0]} to {available[-1]}'
    return 'None to ' + str(available[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository_path', type=Path, nargs='?', default=PAPER)
    root = parser.parse_args().repository_path
    gv = root / 'data/gv'
    spec = json.loads((gv / 'analysis_specification.json').read_text(encoding='utf-8'))
    horizon = spec['main_horizon_days']
    levels = {
        day(r['date']): float(r['raw_paired_secondary_cm'])
        for r in rows(gv / 'gv_daily_products.csv')
        if '2024-01-01' <= r['date'] <= spec['secondary_coverage_end'] and r['raw_paired_secondary_cm']
    }
    labels, onsets = city_windows(levels, horizon, spec['city_reference_cm'])
    negative = {t for t, high_water in labels.items() if not high_water}
    scores = read_scores(root, horizon)
    if any(labels.keys() - series.keys() for series in scores.values()):
        raise ValueError('Missing city opportunity in a forecast series')
    lstm_runs = [series for (model, seed), series in scores.items() if model == LSTM]
    false_counts = [sum(series[t] > FIXED_TRIGGER for t in negative) for series in lstm_runs]
    target = Fraction(sum(false_counts), len(false_counts))
    budget = int(target)

    impacts = sorted(day(row['first_documented_date']) for row in
                     rows(root / 'source_gv_catalogue/data/events.csv')
                     if row['category'] == 'CONFIRMED_FLUVIAL_IMPACT')
    runs = [(model, seed, 'fixed', FIXED_TRIGGER, series) for (model, seed), series in sorted(scores.items())]
    for (model, seed), series in sorted(scores.items()):
        if model in (PERSISTENCE, LSTM):
            runs.append((model, seed, 'city_budget', budget_trigger(series, negative, budget), series))
    summaries, notices = [], []
    for model, seed, rule, trigger, series in runs:
        sent = {t for t in labels if series[t] > trigger}
        alarms = len(sent & negative)
        summaries.append(dict(model=model, seed=seed, trigger_rule=rule, trigger_m=trigger,
                              city_windows=len(labels), negatives=len(negative), false_sends=alarms,
                              false_per100=100 * alarms / len(labels), sends=len(sent),
                              target_false_count=str(target), budget_count=budget))
        for kind, dates in [('gauge', onsets), ('impact', impacts)]:
            for s in dates:
                prior = set(range(s - horizon, s))
                available = prior & series.keys()
                eligible = available & labels.keys() if kind == 'gauge' else available
                if kind == 'gauge' and available != prior:
                    raise ValueError(f'Incomplete issue-date history for gauge onset {iso(s)}')
                dates = sorted(t for t in eligible if series[t] > trigger)
                first = dates[0] if dates else None
                start, end = first, first
                if first:
                    while start - 1 in series and series[start - 1] > trigger:
                        start -= 1
                    while end + 1 in series and series[end + 1] > trigger:
                        end += 1
                notices.append(dict(model=model, seed=seed, trigger_rule=rule, trigger_m=trigger,
                                    event_type=kind, onset=iso(s), available_dates=len(available),
                                    eligible_dates=len(eligible), first_send=iso(first) if first else '',
                                    lead_days=s-first if first else '', sends_in_window=len(dates),
                                    send_dates='|'.join(iso(t) for t in dates),
                                    first_run_start=iso(start) if first else '',
                                    first_run_end=iso(end) if first else ''))

    # Compare the independent reconstruction with the daily 4 m series.
    def fixed(row):
        return (row['mode'] == 'P1' and row['horizon'] == str(horizon)
                and float(row['upstream_threshold_m']) == FIXED_TRIGGER and row['gate'] == 'level'
                and row['policy'] == 'daily' and (row['model'], int(row['seed'])) in scores)

    counts = {(r['model'], int(r['seed'])): (int(r['fp_windows']), int(r['n_opportunities']))
              for r in rows(gv / 'gv_seed_window_results.csv')
              if fixed(r) and r['product'] == spec['secondary_city_product']}
    for r in summaries:
        if r['trigger_rule'] == 'fixed' and counts[r['model'], r['seed']] != (r['false_sends'], r['city_windows']):
            raise ValueError('Fixed-trigger counts disagree with the city replay')

    saved = {(r['model'], int(r['seed']), 'gauge', r['onset']): r['warning_dates']
             for r in rows(gv / 'gv_episode_details.csv')
             if fixed(r) and r['product'] == spec['secondary_city_product']}
    saved.update({(r['model'], int(r['seed']), 'impact', r['documentary_anchor']): r['message_dates']
                  for r in rows(gv / 'gv_documentary_case_details.csv') if fixed(r)})
    current = {(r['model'], r['seed'], r['event_type'], r['onset']): r['first_send']
               for r in notices if r['trigger_rule'] == 'fixed'}
    if current != {k: dates.split('|')[0] for k, dates in saved.items()}:
        raise ValueError('Fixed-trigger notice dates disagree with the city replay')

    write_csv(PAPER / 'analysis/city_budget_runs.csv', summaries)
    write_csv(PAPER / 'analysis/city_budget_leads.csv', notices)
    table_rows = []
    for model, label in [(PERSISTENCE, 'Persistence, budget-matched'), (LSTM, 'LSTM C, budget-matched')]:
        run_notices = [r for r in notices if r['model'] == model and
                       r['trigger_rule'] == 'city_budget' and r['event_type'] == 'impact']
        leads = [lead_range([r['lead_days'] for r in run_notices if r['onset'] == iso(s)]) for s in impacts]
        table_rows.append(' & '.join([label] + leads) + r' \\')
    (PAPER / 'tables/impact_budget.tex').write_text('\n'.join(table_rows) + '\n', encoding='utf-8')
    print(f'City evaluation includes {len(labels)} eligible windows and {len(negative)} negative windows.')
    for r in summaries:
        if r['trigger_rule'] == 'city_budget':
            print(r['model'], r['seed'], 'trigger', format(r['trigger_m'], '.12g'),
                  'false sends', r['false_sends'], 'budget', budget)


if __name__ == '__main__':
    main()
