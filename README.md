# Rio Doce flood forecasts and notifications

This repository reproduces the evaluation of forecast-based notifications for the Rio Doce and Governador Valadares. It contains the archived predictions supplied by CENIBRA, their verification records, the notification rules and the tables and figures generated from them. The industrial records and forecast archive require authorization from CENIBRA for distribution.

## Reproduce the evaluation

Use Python 3.9 or later with assertions enabled. Figure generation requires pdfLaTeX with TikZ, and the Poppler commands `pdfimages` and `pdftotext`. The main analysis uses the Python standard library. Run from the root of an extracted repository.

```sh
python3 scripts/verify_manifest.py
python3 scripts/rebuild.py
```

The first command verifies the distributed files. The second regenerates the fourteen tables and nine figures and checks the forecast errors, episode replay and city verification. To copy results into a local LaTeX project as part of the rebuild, add `--export-to /path/to/paper` to the second command. The destination must contain its own `main.tex`. Generated table fragments are under `tables/` and figures are under `figures/`. The five plot-source CSVs and corresponding TeX files are in `plot_sources/`. All nine figures use `analysis/figure_style.py`. Python, TeX and Poppler versions can affect PDF serialization.

## Inputs and units

- `source_experiment/dados_individuais/` contains paired forecasts and observations, the episode catalogue and auxiliary historical summaries. The MAX files cover 1 January 2023 through 30 September 2026. P0 retains development fits and P1 updates eligible components annually. Historic episode dates are available before the forecast period. The model catalogue and specification sheets document the training choices and the identifiers of the source implementation. These exports support replay from the stored predictions.
- `source_gv_hidroweb/` contains ANA records for station 56850000. `data/gv/` contains the normalized observations, window labels and notification decisions. The study uses 2023 quality-controlled daily means and a separate 2024 to 2026 series of paired readings. The 3.60 m reference applies to the city station.
- `source_gv_catalogue/` preserves the sources and dates of the reported impacts. Documentary checks use all preceding send dates. Gauge verification uses eligible windows at the city station. A single flood can appear in both records.
- `source_gv_association/` contains the supplied historical figure. Its four observation layers, fitted segments, interval endpoints, counts and labeled estimates support regeneration of the historical comparison using `analysis/historical_figure.py`. The graphic contains no individual dates. An independent regression fit requires the original dated industrial and city pairs.
- `data/derived/` contains the intermediate records for upstream errors, crossings, sends and delivery scenarios. Fields and filenames inherited from the original export keep their identifiers. Coverage uses distinct eligible episodes. False-alarm rates count false sends per 100 eligible dates.
- `data/specifications/` supplies the definitions, model descriptions and documented evidence rendered by `analysis/descriptive_tables.py`. The other table rows are calculated from numerical inputs. Cartographic vertices and source attribution are stored under `analysis/map/`.

## Budgets and receipt

`analysis/event_scores.py` computes the best timely score and its false-alarm cost separately for each run and onset. Scores tied with an episode's best timely score on a negative date also count toward its minimum cost. The budget uses a strict exceedance test. `analysis/budget_summary.py` ranks one row per configuration with average ranks for ties. It writes `budget_rank_correlations.csv`, `budget_to_seventy.csv` and `budget_by_run.csv`. Repeated seeds share the same episodes.

The temporal evaluation in `analysis/split_triggers.py` uses the P1 forecasts in the archive. It selects a trigger per configuration, seed and budget on issue dates from January 2023 through 15 September 2024. All calibration windows end by 30 September. The trigger stays fixed from October 2024 through September 2026. `split_trigger_runs.csv` records the 28 full-precision thresholds, realized false alarms and covered onsets. `split_trigger_summary.csv` gives coverage and realized rates for the ten configurations. The table fragment is `tables/split_triggers.tex`.

`analysis/city_budget.py` constructs negative city dates under the level rule. It applies the same integer budget of 70 false alarms to persistence and separately to each LSTM C seed. It also checks the daily score sequence of climatology at its fixed trigger. `city_budget_runs.csv` gives the unrounded trigger, numbers of false sends and realized rates. `city_budget_leads.csv` records the first send, lead and individual dates of qualifying sends for each gauge crossing and impact. It identifies the entire consecutive run containing the first send. The maximum lead for these comparisons is fifteen days. `analysis/merge_sensitivity.py` repeats the upstream comparison with three recession intervals, keeping the false-alarm rates fixed.

For validation forecasts from earlier years, run the command below with a time-stamped CSV in the same format as the MAX forecast files. Include persistence and the configurations and seeds to be evaluated. Each forecast must be out of fold. The script selects thresholds on the six development folds and applies them unchanged to the evaluation data.

```sh
python3 analysis/development_triggers.py development_forecasts.csv . calibrated_results.csv
```

The independent-loss analysis uses the number of timely sends. The outage analysis uses their calendar dates. The replay records opportunities for receipt and contains no observations of actual delivery.

## Rebuild intermediate records

The standard rebuild starts from the archived records and checks the published analyses against independent computations. The following optional workflow reconstructs the upstream and city intermediate records in a separate copy of the repository. It requires Python 3.10 or later, NumPy and pandas as specified in `requirements.txt`.

```sh
python3 source_gv_catalogue/scripts/rebuild_daily.py
python3 scripts/replay_upstream.py
python3 scripts/test_upstream.py
python3 scripts/prepare_gv.py
python3 scripts/evaluate_gv.py
python3 scripts/test_gv.py
python3 scripts/prepare_upstream_plots.py
python3 scripts/prepare_gv_plot.py
python3 scripts/rebuild.py
```

