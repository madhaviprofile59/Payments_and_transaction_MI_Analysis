# Reporting definitions

Each accepted transaction contributes once to its segment and date. Rates are fractions in the reports. Divide group totals before rounding. A zero denominator produces a blank.

| Measure | Calculation |
|---|---|
| Transactions and value | Count and total amount of all accepted payments, including Pending |
| Completed value | Sum of amounts with Completed status |
| Decided | All accepted payments except Pending |
| Success, decline, failure and reversal rates | Corresponding status count divided by decided payments |
| Fee income and yield | Total fees, then fees divided by the value of payments with positive fees, multiplied by 10,000 basis points |
| SLA compliance | Count taking at most 2,000 ms divided by all accepted payments |
| Mean and P95 | Arithmetic mean and linearly interpolated 95th percentile of individual processing times |
| Reason rankings | Dense descending ranks by transaction count and affected amount separately for Failed and Declined |
| Alert rate | Alerts divided by all accepted payments |
| Precision and detection | Alerted confirmed fraud divided by alerts and by confirmed fraud respectively |
| Missed fraud and false alerts | Confirmed fraud without alerts and alerts without confirmed fraud respectively |
| Fraud loss, prevention and recovery | Confirmed fraud amounts for Completed, Declined or Failed combined, and Reversed respectively. Pending is excluded from all three. |

## Statistical checks

- Precision and detection use 95% Wilson intervals. Observations are treated as independent. Repeated customers or common incidents can violate that assumption.
- Simulate alerts at risk scores greater than or equal to each cutoff from 30 to 90 in steps of five. Hold labels fixed. Compare demand with 10 daily reviews for one analyst without carryover, an illustrative assumption.
- Flag a day if either failure rate or P95 exceeds its own unweighted daily mean plus three sample standard deviations across the full extract. Including incidents in the baseline can mask less extreme events.
- Compare failure and decline separately against other decided outcomes by channel with Pearson chi-square. Cramer's V measures association strength. Kruskal-Wallis compares distributions across channels. The bootstrap compares Direct Debit minus Bank Transfer medians using 2,000 within-channel resamples, seed 42 and 95% percentile intervals. Multiple comparisons and channel selection make these exploratory.
