# Payments and transaction MI

Phase 1 turns the synthetic January–March 2026 payment export into an accepted dataset, traceable exceptions and operational and fraud reports. The source contains 50,000 records and 14 fields.

## Reproduce the reports

Run these commands from the repository root in Windows PowerShell with Python 3.13. The tested interpreter was Anaconda Python 3.13.5. If using Anaconda, start in its activated prompt.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_phase1.py --verify
```

The runner executes Python cells in notebook order with separate namespaces and temporary working directories. It validates the expected input size, source integrity, reporting population and totals. With `--verify` it repeats the run and compares every generated CSV byte for byte before publishing. Omit that option for a single run. Run IDs and timestamps naturally vary.

For interactive review, launch `.\.venv\Scripts\python.exe -m jupyterlab` and run notebooks 01 to 05 in order, restarting the kernel for each. Manual execution updates individual outputs. Rerun the command above to refresh the verification manifest.

| Notebook | Responsibility |
|---|---|
| [01 Ingestion](python/01_ingestion_and_profiling_payments.ipynb) | Preserve source text, profile fields and log conversion issues |
| [02 Filtering](python/02_heuristic_exception_filtering_payments.ipynb) | Assign one outcome per row, standardise labels and record reasons |
| [03 Overall KPIs](python/03_payment_metrics_and_kpis.ipynb) | Calculate the overall baseline |
| [04 Payments MI](python/04_payments_mi_analysis.ipynb) | Reconcile five breakdowns and rank unsuccessful payment reasons |
| [05 Monitoring](python/05_monitoring_and_statistical_analysis.ipynb) | Assess alerts, simulate thresholds, flag incidents and compare channels |

## Which files to use

| Current file | Purpose |
|---|---|
| [Source](raw/Payments_Transaction_Monitoring.csv) | Immutable input |
| [Accepted payments](processed/accepted_payments.csv) | 49,180 payments for MI and SQL staging |
| [Rejected payments](rejected/rejected_payments.csv) | 560 hard failures |
| [Review payments](review/review_payments.csv) | 260 payments awaiting a business decision |
| [Run manifest](audit/phase1_run.json) | Published CSV checksums, input checksum, counts and repeatability result |
| [Quality summary](audit/quality_summary.csv) | Outcome totals alongside field profiles, reason counts and exclusion splits in audit/ |
| [Overall MI](reports/mi_summary/mi_overall_summary.csv) | Overall KPIs alongside the segment, calendar and reason reports |
| [Monitoring](reports/statistical_analysis/monitoring_effectiveness.csv) | Confidence intervals alongside threshold, incident and channel tests |

**Legacy files** — exclude `processed/final_accepted_payments.csv`, all `*_df.csv` files and `processed/audit_file.json` from reporting. They predate the corrected split. The staged CSV contains all rows and is for validation only.

See the [data dictionary](documentation/data_dictionary.md), [validation rules and staging handoff](documentation/validation_rules.md), [metric definitions](documentation/metric_definitions.md) and [findings](documentation/findings.md). Phase 1 ends at the accepted CSV. No database connection or BI refresh is required for the Python run.

