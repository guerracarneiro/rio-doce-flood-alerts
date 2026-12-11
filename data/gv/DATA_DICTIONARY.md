# Destination data dictionary

## Conventions

Dates are local calendar dates as written in the original HidroWeb export. Conventional readings remain at their original 07:00 and 17:00 labels. No UTC conversion or hourly interpolation is inferred. Original stage units are cm. `*_m` variables and figure values explicitly divide stage by 100. Source predictor thresholds remain in the independent source series, not in the GV gauge.

`NivelConsistencia=1` is raw and `=2` is quality-controlled (consistido) according to export metadata. `MediaDiaria=0` is instantaneous and `=1` is a daily mean. Status 1 is real, 2 estimated, 3 doubtful, 4 dry gauge, 0 blank/missing. An empty raw status remains unspecified, not identical to status 1. Source metadata are preserved in `stage_export_header.txt` and `discharge_export_header.txt`.

## Hydrometry

- `gv_observations_long.csv` expands monthly rows by actual valid day. It includes observation type, date, time, consistency, daily-mean flag, value, status, source-row identity, and conflict information. It preserves the whole supplied historical archive, not just the forecast years.
- `gv_monthly_metadata.csv` retains monthly summary fields, which are not treated as daily peaks.
- `duplicate_observation_audit.csv` records repeated keys. `conflicting_observations.csv` is header-only when no conflicts exist.
- `gv_daily_products.csv` keeps raw and quality-controlled means, individual 07h/17h raw readings and status, paired-reading count, and named analysis products. `qc_mean_primary_cm` includes only quality-controlled means with status 1. `raw_paired_secondary_cm` requires both usable raw readings. `raw_mean_secondary_cm` is a separate sampling sensitivity.
- `gv_coverage_by_year.csv` counts calendar and usable observations by product. `preprocessing_report.json` records source hashes, product endpoints, duplicates and impossible dates. A complete calendar is not claimed to be complete observations.

## Verification

`gv_evaluation_cohorts.csv` gives `n_opportunities`, positive and negative future windows, incomplete-window exclusions, available and full-history episodes for every product and horizon. A valid window has current destination value below360 and all future H product values observed within that product's coverage interval. All predictor thresholds share the same cohort.

`gv_seed_window_results.csv` preserves individual model/seed/mode/horizon/source-threshold/gate/policy/product results. `gv_window_summary.csv` averages metrics over seeds after calculation and retains minima/maxima as seed spread, not confidence intervals. Counts can therefore be fractional in LSTM summaries. `tp_windows`, `fp_windows`, `fn_windows`, and `tn_windows` are window counts. Precision divides by emitted messages and recall by positive windows. `false_per100` divides FP by all eligible opportunities. They are not urban-impact confusion matrices.

`n_full_stream_messages` counts emissions across the full forecast chronology, unlike `n_emitted_eligible`, which counts the verification subset. Policy state evolves on the full chronology even when a target product is missing. `level` means predicted source maximum alone exceeds u. `source_crossing` also requires the latest available source value at or below u. Neither uses destination outcomes to emit.

`gv_hydrometric_episodes.csv` gives consecutive above-reference runs. `onset_verified` requires a preceding observed below-reference value. `end_verified` distinguishes observed recovery from a gap or boundary. Only full H-day pre-event support enters main episode denominators. `gv_episode_details.csv` records matching dates and lead, with zero coding no timely message. Displays use a dash for this case, not a zero-day forecast.

`C1`, `C3`, `C7`, and `C15` are fractions of all eligible product episodes covered with at least that many calendar days of lead. Missed episodes stay in the denominator. These are different from window recall and do not predict the peak time.

## Documentary evidence

`source_gv_catalogue/data/events.csv` remains the original five-cluster catalogue. Only `CONFIRMED_FLUVIAL_IMPACT` cases enter documentary lead comparisons. The additional hydrometric and reflux cases are preserved for discussion.

`gv_documentary_case_details.csv` preserves each seed's messages before each first documented date. `observed_anchor_lead_days` is the earliest qualifying lead within H, not the time to an independently measured physical onset. Zero indicates no qualifying message. `n_available_pre_anchor_origins` is 7 for January2023 and 15 for the later cases. `full_H_history` flags this left censoring.

`gv_documentary_case_summary.csv` averages case metrics over seeds and retains ranges. `gv_documentary_fullwindow_summary.csv` uses only the two cases with full 15-day histories. No negative urban-impact days are invented and no false-impact warning rate or F1 is calculated from documentary silence.

`gv_notification_emissions.csv` gives emitted source indicator dates for H15/P1 across all threshold/gate/policy settings. Later target labels are absent from generation. Original source source identifiers and model strings are documented in script mappings.

## Main and sensitivity products

1. `QC_daily_mean_2023` is primary and limited to 2023-01-01 through 2023-12-31.
2. `RAW_paired_2024_2026` is explicitly exploratory and covers 2024-01-01 through 2026-07-31.
3. `RAW_paired_2023` checks sampling without replacing the primary consistency designation.
4. `RAW_daily_mean_2024_2026` checks mean versus paired maximum in the later raw period.

The destination reference is >=360cm for all products. This evaluates the stated products against the reference, not a guarantee of no intraday or neighborhood flooding. There is no fitting, data-driven threshold optimization, or source-to-city numerical level transformation.
