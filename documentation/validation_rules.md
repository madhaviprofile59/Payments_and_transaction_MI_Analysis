# Data quality and SQL handoff

1. Check the source schema and preserve all original values. A blank is empty after trimming. The [column profile](../audit/column_profile.csv) reports blanks before replacement. The [conversion log](../audit/conversion_failures.csv) counts field errors, so it can contain multiple entries per row.
2. Reject invalid dates, blank IDs, later duplicate IDs, unrecognised statuses, non-numeric or non-finite measures, negative times or fees, scores outside 0–100 and flags other than 0 or 1. Compare later copies to the first occurrence of each trimmed ID using all original fields. Any text difference makes the copy conflicting. The first row must still pass the other rules.
3. Among remaining payments, review negative amounts, amounts above GBP 50,000 and Completed transactions with a reason. Exactly GBP 50,000 is within the limit. Hard failures take priority. Preserve every matching code within the assigned outcome.
4. Standardise spacing and casing. Replace a missing customer with UNKNOWN and a missing Failed or Declined reason with Unknown. Preserve both missingness indicators. An unexpected accepted channel stops publication by the runner.
5. Reconcile source positions 2 through 50,001 exactly once. [Reason counts](../audit/exception_counts_by_reason.csv) can overlap. [Channel and month counts](../audit/exclusions_by_channel_month.csv) count each excluded payment once, including an Invalid date bucket.

## Phase 2 boundary

Use only [accepted_payments.csv](../processed/accepted_payments.csv) for transaction staging. Match its checksum to the [published manifest](../audit/phase1_run.json) and its run ID to the [ingestion audit](../audit/audit_file.json). Carry the run ID and three outcome counts into the database load audit. Apply the [column types](data_dictionary.md), validate keys, domains and counts in staging, then promote inside a transaction with duplicate-safe reruns. Reconcile to the overall MI before refreshing BI.

Phase 1 does not call MySQL. PyMySQL 1.2.4 was present in the development environment and is optional for a separate MySQL loader. Keep credentials outside source control.
