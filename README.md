# Payments & Transaction Monitoring | Performance, Fraud & Service Levels

## Project Overview

This project analyses **50,000 synthetic payment records** from January to March 2026. It examines how reliably payments were processed, where delays occurred and how well fraud alerts identified confirmed cases.

Of the 49,180 payments accepted for reporting, **82.81% met the two-second processing target**. Fraud monitoring detected **221 of 319 confirmed cases**. The analysis explores what operations teams could investigate and what a change in the alert threshold would cost in missed cases.

[Tableau workbook](tableau/Payments.twbx) · [Python notebooks](python/) · [MySQL scripts](sql/mysql/) · [Analysis results](reports/)

![Executive Payments dashboard showing monthly volume, value, success, fees, SLA compliance and alert precision](tableau/screenshots/executive.jpg)

*The executive dashboard shows the full quarter. The changes beneath the cards compare March with February. The performance targets are illustrative.*

## Business Objectives

- How did payment volumes, values, success rates and fee income change each month?
- Which channels missed the processing target, and which reasons accounted for the most failures and declines?
- Did any day show unusually high failure rates or processing times?
- How many confirmed fraud cases did alerts detect, and how would a different risk threshold affect the review workload?
- Can the reporting figures be traced back to the original records and reconciled across Python, MySQL and Tableau?

## Tools and Technologies

| Tool | Role in the project |
|---|---|
| Python, pandas and NumPy | Data profiling, validation, exception handling and payment metrics |
| SciPy | Confidence intervals and statistical comparisons across channels |
| MySQL 8 and PyMySQL | Staging, controlled loading, audit records and four reporting views |
| Tableau Public and Hyper | Interactive dashboards, calculated measures and threshold simulation |

## ETL Workflow

```mermaid
flowchart TD
    A[Raw payments CSV] --> B[Python profiling and validation]
    B --> C[Accepted payments]
    B --> D[Rejected records with reasons]
    B --> E[Review queue with reasons]
    C --> F[Python KPIs and statistical analysis]
    C --> G[MySQL staging]
    F --> H{Counts and KPIs match?}
    G --> H
    H -->|No| I[Roll back and record failure]
    H -->|Yes| J[Validate final table and reporting views]
    J -->|Checks pass| K[Commit and record successful load]
    J -->|Checks fail| I
    K --> L[Tableau extract and dashboards]
```

**Extract.** Python read the [original CSV](raw/Payments_Transaction_Monitoring.csv) as text, recorded the source filename and run ID, and assigned a source row number before converting any values.

**Transform.** Python classified each row, standardised accepted payments and calculated the reporting measures independently of SQL. This provided a baseline for checking the database load.

**Load.** The [MySQL loader](load_mysql.py) staged the accepted records and compared them with the Python results. Tableau then used a [read-only export](tableau/export_mysql.py) of the validated database, with one row per transaction.

## Data Cleaning and Validation in Python

The [ingestion notebook](python/01_ingestion_and_profiling_payments.ipynb) profiled the 14 source fields for missing values, duplicate IDs, inconsistent labels, invalid dates and numeric ranges. The [filtering notebook](python/02_heuristic_exception_filtering_payments.ipynb) applied the business rules.

- Preserved original values and logged conversion failures so each exception could be traced to its source.
- Compared repeated transaction IDs with their first occurrence. All 80 later copies contained conflicting values.
- Checked dates, payment statuses, fees, processing times and risk scores. Only 0 and 1 were valid alert and fraud flags.
- Sent negative amounts, payments above £50,000 and completed payments with a failure reason for review. A hard validation failure took priority over a review warning.
- Standardised channel, merchant, country and status labels. Retained missing customer IDs and missing failure or decline reasons with explicit flags.
- Checked that every source row appeared exactly once across the three outcomes and summarised exceptions by reason, channel and month.

| Outcome | Records | Share of input | Reporting treatment |
|---|---:|---:|---|
| [Accepted](processed/accepted_payments.csv) | 49,180 | 98.36% | Included in payment and fraud metrics |
| [Rejected](rejected/rejected_payments.csv) | 560 | 1.12% | Excluded after validation failures |
| [Review](review/review_payments.csv) | 260 | 0.52% | Held for a business decision |
| **Total** | **50,000** | **100%** | **All records accounted for** |

The [review queue](audit/exception_counts_by_reason.csv) contained 140 negative amounts, 90 status contradictions and 30 high-value payments. Those 30 payments alone totalled **£4,762,069.45**, so the reported value covers only the accepted population.

## MySQL Data Loading and Audit

The [database schema](sql/mysql/01_schema.sql) separates staging, final transactions and audit evidence in **payments_analysis**. The loader imported 25 CSVs. Only the accepted file supplied transactions for reporting. The raw data, exceptions, mappings and Python reports remained available in separate reference tables.

| Table | Purpose |
|---|---|
| `payment_stage` | Holds typed payments for duplicate, missing-value, range and status checks before promotion. |
| `transactions` | Stores one row per accepted transaction. The primary key prevents duplicate IDs. Constraints enforce valid channels, statuses, amounts, scores and flags. |
| `load_audit` | Records the run ID, Python run ID, source file, timestamps, outcome counts, staged and final counts, status and any error. |
| `validation_evidence` | Retains expected and actual values and the pass or fail result for each check. |
| `csv_inventory` | Records the source filename, destination table, row count and checksum for each imported CSV. |

The loader uses a **full refresh inside a database transaction**. It checks the staged population and all 30 overall Python measures, replaces the final rows, then checks the final measures and reporting views before committing. A failed check rolls back the data changes and records the failure.

**Load results.** Two consecutive runs each passed 832 checks and finished with **49,180 staged and 49,180 final transactions**. The Tableau export also matched 180 monthly channel comparisons and 90 daily records against the reporting data.

[Staging checks](sql/mysql/03_validation.sql) · [KPI reconciliation](sql/mysql/04_overall.sql) · [Audit queries](sql/mysql/05_review.sql) · [Tableau comparison results](tableau/reconciliation.csv)

## SQL Reporting Views

The [four reporting views](sql/mysql/02_views.sql) calculate rates from group totals. A zero denominator returns a blank result. MySQL uses ranked processing times and interpolation to match Python’s 95th percentile (P95).

### 1. Executive Payments MI

`vw_executive_payments_mi` returns one row per **month and payment channel**. It reports total and decided transactions, payment value, success, decline, failure and reversal rates, fee income, fee yield, SLA compliance, alerts and confirmed fraud. It supports month-on-month comparisons across the five payment channels.

### 2. Failure, Decline and Processing SLA

`vw_failure_decline_processing_sla` groups **non-completed payments by channel and reason**. It separates failed, declined and reversed counts and values, shows pending counts, and calculates each group’s share of non-completed payments. Average time, P95 and SLA breaches help operations teams compare frequent problems with expensive ones.

### 3. Monitoring Effectiveness and Fraud

`vw_monitoring_effectiveness_fraud` provides four separate breakdowns by **merchant category, payment channel, country and risk band**. Each includes sample size, alerts, alert rate, confirmed fraud, precision, detection, missed cases and fraud values. Select one breakdown at a time because the same transactions appear in each.

### 4. Daily Trend, Incident and Data Completeness

`vw_daily_payments_sla_quality` reports **daily** volume, failures, affected value, failure rate, P95 and SLA compliance. It adds seven-day rolling averages, incident flags and missing-customer and missing-reason shares. Rejected and review counts come from the load audit and apply to the whole extract.

## Payment Performance Results

The [overall results](reports/mi_summary/mi_overall_summary.csv) include 233 pending transactions in volume and value. The four outcome rates use the 48,947 payments with a final decision.

| Measure | January–March 2026 result |
|---|---:|
| Accepted payments | 49,180 |
| Total payment value | £10,396,187.91 |
| Completed payment value | £9,268,822.52 |
| Completed | 44,993 (91.92%) |
| Declined | 1,964 (4.01%) |
| Failed | 1,413 (2.89%) |
| Reversed | 577 (1.18%) |
| Fee income | £14,849.03 |
| Fee yield on fee-paying payment value | 15.69 basis points |
| Processed within two seconds | 40,727 (82.81%) |
| P95 processing time | 3,536 ms |

## Advanced Analysis in Python

### Payment patterns and channel comparisons

The [payments analysis](python/04_payments_mi_analysis.ipynb) compared channels, merchant categories, countries, months and days. It ranked failure and decline reasons separately by frequency and affected payment value.

The [statistical analysis](python/05_monitoring_and_statistical_analysis.ipynb) examined whether the observed channel differences were large enough to matter operationally.

| Method | Result | Interpretation |
|---|---|---|
| Chi-square tests and Cramér’s V | Failure and decline rates both differed across channels (p < 0.001). Effect sizes were 0.048 and 0.054. | The association was statistically significant but small. Channel alone explains little of the outcome variation. |
| Kruskal–Wallis tests | Processing times and transaction amounts differed across channels (both p < 0.001). | At least one channel differed in each comparison. The tests do not identify the cause. |
| Bootstrap with 2,000 resamples | Direct Debit’s median processing time exceeded Bank Transfer’s by 627 ms (95% interval 579–685 ms). Its median payment amount was £186.01 lower. | The timing gap merits investigation. The two channels also handled different payment values. |

These comparisons are exploratory. The analysis examined several outcomes, and repeated customers or shared incidents may affect the independence of observations.

[Statistical tests](reports/statistical_analysis/statistical_tests.csv) · [Bootstrap results](reports/statistical_analysis/bootstrap_comparisons.csv)

### Fraud detection and threshold simulation

The recorded rule generated **664 alerts**. Of these, 221 corresponded to confirmed fraud and 443 were false alerts. A further 98 confirmed cases received no alert.

| Measure | Calculation | Result | 95% Wilson interval |
|---|---|---:|---:|
| Alert precision | 221 detected cases ÷ 664 alerts | 33.28% | 29.80%–36.95% |
| Fraud detection rate | 221 detected cases ÷ 319 confirmed cases | 69.28% | 64.01%–74.09% |

The [simulation](reports/statistical_analysis/threshold_sweep.csv) tested 13 score thresholds from 30 to 90. It assumed one analyst could review 10 alerts per day without carrying work forward. This is an illustrative capacity assumption.

| Score threshold | Alerts | Precision | Detection | Missed fraud | Days over capacity |
|---|---:|---:|---:|---:|---:|
| 55 | 1,312 | 18.90% | 77.74% | 71 | 76 |
| **60 (current)** | **664** | **33.28%** | **69.28%** | **98** | **13** |
| 65 | 361 | 53.46% | 60.50% | 126 | 0 |

### Incident detection

Python calculated separate upper limits for daily failure rate and P95 processing time using the 90-day mean plus three sample standard deviations. **17 February 2026** exceeded both limits. The failure rate reached 20.93% against 8.97%, and P95 reached 10,552.5 ms against 5,923.5 ms.

## Tableau Dashboards

The [Tableau workbook](tableau/Payments.twbx) uses a local Hyper extract. Shared filters cover channel, merchant category, country, status, risk band, month and day. The **Payment detail** tab shows all accepted transactions by default and follows the selected filters.

### 1. [Executive Payments](#project-overview)

The opening dashboard compares monthly volume and value, payment outcomes, fees, service levels and alert precision. The [Tableau calculations](tableau/calculations.csv) use aggregated counts and values, with safe division for empty groups.

### 2. Payment Operations

Which channels miss the two-second target, and what causes unsuccessful payments?

![Payment Operations dashboard comparing outcomes, failure reasons, SLA compliance and P95 by channel](tableau/screenshots/operations.jpg)

### 3. Fraud Monitoring

How much fraud does the current rule detect, and how would the workload change at a different threshold? The matrix shows confirmed cases alongside the payment count in each cell. The simulation leaves the recorded results unchanged.

![Fraud Monitoring dashboard with Wilson intervals, merchant and channel sample sizes, fraud values and a score simulation](tableau/screenshots/fraud.jpg)

### 4. Daily Performance and Data Quality

When did transaction failures spike, and how complete was the underlying data? The incident limits use the full quarter and stay fixed when filters change.

![Daily Performance dashboard showing the 17 February failure spike and the data quality summary](tableau/screenshots/daily.jpg)

## Key Business Findings

1. **Technical errors were the largest failure category.** They accounted for 704 of 1,413 failures and £191,808.55 in affected payments. Check retry outcomes and processor logs before estimating financial loss.
2. **Processing speed varied substantially by channel.** Direct Debit met the two-second target for 34.46% of payments and Bank Transfer for 58.09%. The other three channels each exceeded 93%. Confirm that the timing fields cover equivalent processing stages before changing service targets.
3. **The February incident warrants investigation.** On 17 February, 113 payments worth £37,801.96 failed. Compare system changes and processor events with the timing spike. The data alone cannot establish the cause.
4. **A higher alert threshold would reduce workload but miss more fraud.** Moving from 60 to 65 would remove 303 alerts and miss 28 additional confirmed cases. Keep 60 as the baseline until the team estimates the value of those cases and verifies actual review capacity.

## Conclusion

The analysis reconciled all 50,000 source records and linked payment-level evidence to four Tableau dashboards. The clearest operational priorities are to investigate the February incident and check whether the same processing target suits every channel. For fraud monitoring, the next decision depends on the cost of missed cases as well as the number of alerts analysts can review.
