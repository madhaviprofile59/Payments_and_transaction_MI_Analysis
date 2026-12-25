# Transaction data dictionary

The raw export is read as strings with automatic null conversion disabled. The staged file adds source_row. The accepted file contains the following columns. CSV consumers must assign types explicitly.

| Column | Intended type | Meaning |
|---|---|---|
| transaction_id | Text | Unique accepted payment key |
| transaction_date | Date | Payment date in YYYY-MM-DD format |
| customer_id | Text | Customer reference, possibly UNKNOWN |
| payment_channel | Text | Bank Transfer, Card Online, Card Present, Direct Debit or Mobile Wallet |
| merchant_category | Text | Merchant sector |
| transaction_amount_gbp | Decimal (18,2) | Payment amount in pounds |
| transaction_status | Text | Completed, Declined, Failed, Reversed or Pending |
| failure_reason | Text | Recorded reason, blank where absent or Unknown when flagged |
| processing_time_ms | Integer | Elapsed processing time in milliseconds |
| risk_score | Integer | Monitoring score from 0 through 100 |
| alert_flag | Binary | Recorded alert |
| confirmed_fraud | Binary | Confirmed fraud outcome |
| fee_gbp | Decimal (18,2) | Payment fee in pounds |
| customer_country | Text | Customer country, preserving UK |
| source_row | Integer | Original record position, starting at 2 after the header |
| missing_customer_flag | Binary | 1 when customer_id was blank |
| missing_reason_flag | Binary | 1 when a Failed or Declined payment had no reason |

Exception files preserve the original 14 fields and source_row plus a pipe-separated reason_code. Staged records can be linked back to the source via source_row even when transaction IDs repeat. See the [observed mappings](../mappings/category_mapping.csv).
