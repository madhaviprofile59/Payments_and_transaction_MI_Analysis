# Payments & Transaction Monitoring | Performance, Fraud & Service Levels

## Project Overview

This project analyses **50,000 synthetic payment records** from January to March 2026. It brings together payment performance and fraud monitoring so operations and risk teams can see where payments fail, how quickly they are processed and how effectively alerts identify fraud.

[View the Tableau workbook](tableau/Payments.twbx) · [Explore the overall results](reports/mi_summary/mi_overall_summary.csv)

---

## Business Objectives

- How do payment volumes, values and success rates change from month to month?
- Which channels miss the two-second processing target, and when did unusual delays occur?
- How many confirmed fraud cases do alerts catch? What would happen if the risk threshold changed?

---

## Dataset Overview

| Classification | Records | Treatment |
|---|---:|---|
| Accepted | 49,180 | Included in performance and fraud reporting |
| Rejected | 560 | Failed validation, including invalid dates and duplicate IDs |
| Review | 260 | Held for investigation, including high-value payments and conflicting statuses |
| **Total** | **50,000** | **All source records accounted for** |

The accepted payments totalled **£10.40 million**. Of the 48,947 payments with a final decision, **91.92%** completed successfully. The remaining 233 pending payments counted towards total volume and value but were excluded from outcome rates.

---

## Tools and Approach

| Tool | Role in the project |
|---|---|
| [Python](python/) | Validated transactions, classified exceptions, measured fraud detection and identified unusual days using statistical control limits. |
| [MySQL](sql/mysql/) | Checked staged records before loading the final table, logged each run and reconciled reporting measures with Python. |
| [Tableau](tableau/Payments.twbx) | Turned a verified MySQL snapshot into four interactive dashboards with shared filters and transaction-level detail. |

## Tableau Dashboards

| Dashboard | What stakeholders can explore |
|---|---|
| Executive Payments | Monthly changes in volume, value, success, fees, service levels and alert precision |
| Payment Operations | Failure and decline reasons, processing times and service-level compliance by channel |
| Fraud Monitoring | Confirmed fraud, missed cases, financial impact and simulated alert thresholds |
| Daily Performance | Daily payment trends, incident flags and data quality |

---

## Key Business Findings

**Processing speed varied by channel.** Only 34.46% of Direct Debit payments and 58.09% of Bank Transfers met the two-second target, compared with at least 93.48% for the other channels. Operations should check whether the same timing rules and service commitments apply across channels.

**17 February stood out.** The failure rate reached 20.93%, above the 8.97% control limit. The [incident](reports/statistical_analysis/incident_analysis.csv) affected 113 failed payments worth £37,801.96. Processor and retry logs would help establish the cause.

**Fewer alerts came at a cost in the simulation.** The current monitoring rule caught 221 of 319 confirmed fraud cases. [Raising the risk threshold](reports/statistical_analysis/threshold_sweep.csv) from 60 to 65 would have reduced alerts from 664 to 361 but missed 28 additional fraud cases. Any change should weigh analyst capacity against the cost of missed fraud.
