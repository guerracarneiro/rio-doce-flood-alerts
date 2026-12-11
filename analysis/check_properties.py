"""Check temporal coverage properties and generate deadlines.csv.

Run with Python 3.9 or later. Uses only the standard library and reads the
archived inputs in place. No fitting or access to external data. All calculations
are per run. Output averages runs without pooling their episode counts.
"""
import csv
import json
from collections import Counter, defaultdict
from datetime import date
from math import isclose
from pathlib import Path
from statistics import mean

if not __debug__:
    raise RuntimeError("Run without Python's -O or -OO switches to enable assertions.")

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
RAW = "source_experiment/dados_individuais/"
DERIVED = "data/derived/"
MODES = ("P0", "P1")
POLICIES = {"daily": "Daily", "cooldown3": "CD-3", "cooldown7": "CD-7", "confirm2": "Confirm-2"}
LSTM = "LSTM_F4F2_A_CLIM"
H, U = 15, 4.0
K = range(1, H + 1)
P = (0.0, 0.10, 0.25, 0.50, 1.0)
Q = (0, 1, 2, 3, 7)
T = (date(2026, 9, 30) - date(2023, 1, 1)).days + 1
assert T == 1369


def day(value):
    return (date.fromisoformat(value) - date(2023, 1, 1)).days


def records(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def schedules(candidate):
    # Apply the policy to the entire issue history before selecting opportunities.
    yield "daily", candidate
    for d in (3, 7):
        sent = set()
        ready = 0
        for t in sorted(candidate):
            if t >= ready:
                sent.add(t)
                ready = t + d
        yield f"cooldown{d}", sent
    yield "confirm2", {t for t in candidate if t - 1 in candidate}


def reconstruct(z, labels):
    excluded = set()
    onsets = []
    for row in records(z, RAW + "F8_G2_EPISODIOS_CATALOGO"):
        if float(row["limiar_m"]) == U:
            a, b = day(row["inicio"]), day(row["fim"])
            excluded.update(range(a, b + 2))
            if row["papel"] == "TESTE":
                onsets.append(a)
    opportunities = set(range(T)) - excluded
    events = [s for s in sorted(onsets) if s >= H and opportunities.intersection(range(s-H, s))]
    assert len(opportunities) == 1280 and len(events) == 10
    traces = {}
    for mode in MODES:
        forecast = defaultdict(dict)
        observed = {}
        for row in records(z, RAW + "F7_PREVISOES_PAREADAS_MAX_" + mode):
            if int(row["h"]) != H:
                continue
            t = day(row["origem"])
            y = float(row["obs_m"])
            assert observed.setdefault(t, y) == y
            key = (row["modelo"], row["semente"])
            assert row["modo"] == mode and t not in forecast[key]
            forecast[key][t] = float(row["pred_m"])
        assert len(forecast) == 14 and {m for m, _ in forecast} == set(labels)
        last = forecast["B_MAX_PERS", "-1"]
        for (m, seed), pred in forecast.items():
            assert set(pred) == set(range(T))
            daily = {t for t in pred if last[t] <= U < pred[t]}
            for policy, sent in schedules(daily):
                traces[mode, m, seed, policy] = [
                    opportunities.intersection(sent, range(s-H, s)) for s in events
                ]
            # A Daily miss means every usable forecast error is at or below
            # minus the observed margin. A missing opportunity also implies a miss.
            for s in events:
                for k in K:
                    dates = [t for t in range(s-H, s-k+1) if t in opportunities and last[t] <= U]
                    assert all(observed[t] > U for t in dates)
                    miss = not daily.intersection(dates)
                    assert miss == all(pred[t]-observed[t] <= -(observed[t]-U) for t in dates)
    archived = {}
    for row in records(z, DERIVED + "episode_warnings"):
        if int(row["horizon"]) != H or float(row["threshold"]) != U:
            continue
        key = tuple(row[f] for f in ("mode", "model", "seed", "policy"))
        s = day(row["onset"])
        dates = {day(t) for t in row["warning_dates"].split("|") if t}
        assert (key, s) not in archived
        archived[key, s] = dates
    assert archived == {(key, s): dates for key, seq in traces.items()
                        for s, dates in zip(events, seq)}
    return events, traces


def score(sequence):
    # Keep episodes with no messages in every calculation.
    size = len(sequence)
    nonempty = [dates for dates in sequence if dates]
    result = {"C": len(nonempty) / size}
    for p in P:
        result["R", p] = sum(1 - p**len(dates) for dates in nonempty) / size
    assert result["R", 0] == result["C"] and result["R", 1] == 0
    result["B", 0] = result["W", 0] = result["C"]
    for q in Q[1:]:
        # A common outage can remove all timely dates of an episode only
        # if its start belongs to the intersection of their feasible starts.
        hits = Counter()
        protected = 0
        for dates in nonempty:
            lo, hi = max(0, max(dates)-q+1), min(T-q, min(dates))
            starts = set(range(lo, hi+1))
            direct = set.intersection(*(set(range(max(0, t-q+1), min(T-q, t)+1)) for t in dates))
            assert direct == starts
            assert (not starts) == (max(dates)-min(dates) >= q)
            hits.update(starts)
            protected += not starts
        result["B", q] = protected / size
        result["W", q] = (len(nonempty) - max(hits.values(), default=0)) / size
        assert result["B", q] <= result["W", q] <= result["C"]
    return result


def verify(events, traces):
    scores = {}
    for key, sequence in traces.items():
        mode, model, seed, policy = key
        daily = traces[mode, model, seed, "daily"]
        assert all(sub <= full for sub, full in zip(sequence, daily))
        first_preserved = all((min(sub) if sub else None) == (min(full) if full else None)
                              for sub, full in zip(sequence, daily))
        all_equal = True
        for k in K:
            timely = [{t for t in dates if s-t >= k} for s, dates in zip(events, sequence)]
            counts = [(len(sub), sum(s-t >= k for t in full))
                      for sub, s, full in zip(timely, events, daily)]
            current = scores[key, k] = score(timely)
            base = scores[(mode, model, seed, "daily"), k]
            assert all(current[j] <= base[j] for j in current)
            if k > 1:
                assert all(current[j] <= scores[key, k-1][j] for j in current)
            assert (current["C"] == base["C"]) == all(n or not m for n, m in counts)
            all_equal &= current["C"] == base["C"]
            for p in P[1:-1]:
                gain = mean(p**n * (1-p**(m-n)) for n, m in counts)
                assert isclose(base["R", p] - current["R", p], gain, abs_tol=1e-13)
                assert (gain > 0) == any(m > n for n, m in counts)
            if policy.startswith("cooldown"):
                d = int(policy[len("cooldown"):])
                for q in Q:
                    if 1 <= q <= d:
                        assert current["B", q] == mean(n >= 2 for n, _ in counts)
        assert all_equal == first_preserved
        if (mode, model, policy) == ("P1", LSTM, "cooldown7"):
            assert first_preserved
    assert len(scores) == 1680
    # Nested schedules are required for the suppression comparison. CD-3
    # and CD-7 select different subsets of Daily, as shown by the third onset.
    for rule, expected in [("daily", [15, 12, 11, 10, 9, 8, 2, 1]),
                           ("cooldown3", [12, 9, 2]), ("cooldown7", [15, 8, 1])]:
        key = ("P1", LSTM, "33", rule)
        assert sorted((events[2]-t for t in traces[key][2]), reverse=True) == expected
        assert scores[key, 15]["C"] == (0 if rule == "cooldown3" else 0.1)
    return scores


def summarize(z, labels, scores):
    grouped = defaultdict(list)
    for ((mode, model, seed, policy), k), values in scores.items():
        grouped[mode, model, policy, k].append(values)
    for filename, kind, param, name in [
        ("delivery_reliability", "R", "loss_probability", "expected_coverage"),
        ("blackout_coverage", "B", "blackout_days", "guaranteed_coverage"),
    ]:
        for row in records(z, DERIVED + filename):
            if int(row["horizon"]) != H or float(row["threshold"]) != U:
                continue
            g = grouped[row["mode"], row["model"], row["policy"], int(row["min_lead"])]
            assert len(g) == int(row["n_seeds"])
            value = mean(x[kind, float(row[param])] for x in g)
            assert isclose(value, float(row[name]), abs_tol=1e-12)
    rows = []
    for m, label in labels.items():
        for rule, name in POLICIES.items():
            for k in K:
                g = grouped["P1", m, rule, k]
                assert len(g) == (3 if label.startswith("LSTM") else 1)
                c = mean(x["C"] for x in g)
                r = mean(x["R", .25] for x in g)
                rows.append(["P1", U, H, label, m, rule, name, k, .25, len(g), 10,
                             format(c, ".12g"), format(r, ".12g")])
    assert len(rows) == 600
    return rows


def main():
    labels = json.loads((BASE / DERIVED / "analysis_metadata.json").read_text())["model_labels"]
    events, traces = reconstruct(BASE, labels)
    scores = verify(events, traces)
    rows = summarize(BASE, labels, scores)
    with (HERE / "deadlines.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mode", "threshold_m", "horizon_days", "model", "model_id", "policy",
                    "policy_label", "min_lead", "p", "n_runs", "n_episodes", "C", "R"])
        w.writerows(rows)
    print(f"Verified {len(scores)} run, policy and lead combinations. Wrote {len(rows)} P1 rows.")
    print("LSTM C under P1 retained the first qualifying date with CD-7 in all three runs.")
    print("Seed 33, episode E3. CD-3 and CD-7 first leads were 12 and 15 days, respectively.")


if __name__ == "__main__":
    main()
