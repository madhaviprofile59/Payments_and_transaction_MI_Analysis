# Payments MI findings | January–March 2026

The synthetic extract contains 50,000 source records. The report covers 49,180 accepted payments. It excludes 560 hard failures and 260 review cases. The 30 payments above GBP 50,000 alone total GBP 4,762,069.45. Resolve these before interpreting accepted value as total business turnover.

## Payment outcomes

Of 48,947 decided payments, 44,993 completed (91.92%). Declines accounted for 4.01% and failures for 2.89%. Follow up the 233 pending records before treating these outcomes as final. Use the [reason rankings](../reports/mi_summary/failure_decline_reasons.csv) to prioritise by both frequency and value.

## Incident on 17 February

The [incident report](../reports/statistical_analysis/incident_analysis.csv) shows 113 failures affecting GBP 37,801.96. The failure rate reached 20.93% against an 8.97% limit. P95 reached 10,552.5 ms against 5,923.5 ms. Compare processor logs and retry volumes that day. The shared spike does not establish why payments failed or how much money was ultimately lost.

## Processing targets

[SLA compliance](../reports/mi_summary/mi_by_channel.csv) was 34.46% for Direct Debit and 58.09% for Bank Transfer, versus at least 93.48% for the other channels. Check whether the timing fields cover equivalent processing stages and whether settlement schedules differ before changing the 2,000 ms target.

## Monitoring and capacity

At 60, 221 of 664 alerts identified fraud (33.28% precision). The system detected 69.28% of 319 confirmed cases and missed 98. Investigate those cases alongside the 443 false alerts. All accepted flags match the rule. The four earlier below-threshold alerts used invalid Y flags.

With an illustrative capacity of 10 reviews per day, demand exceeded capacity on 13 days. [Raising the threshold to 65](../reports/statistical_analysis/threshold_sweep.csv) would reduce alerts to 361 and raise precision to 53.46%, but detection would fall to 60.50%, missing 28 additional cases. Retain 60 pending confirmation of staffing, fraud costs and acceptable missed cases. Test on a later period before deployment.
