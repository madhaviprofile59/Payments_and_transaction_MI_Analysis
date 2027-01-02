WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER (ORDER BY processing_time_ms,transaction_id) AS rn,
 1+0.95*(COUNT(*) OVER ()-1) AS pos FROM payment_stage
), totals AS (
 SELECT COUNT(*) AS transactions, SUM(transaction_status<>'Pending') AS decided_transactions,
 SUM(transaction_status='Pending') AS pending,SUM(transaction_status='Completed') AS completed,
 SUM(transaction_status='Failed') AS failed,SUM(transaction_status='Declined') AS declined,
 SUM(transaction_status='Reversed') AS reversed,SUM(transaction_amount_gbp) AS transaction_value_gbp,
 SUM(IF(transaction_status='Completed',transaction_amount_gbp,0)) AS completed_value_gbp,
 SUM(fee_gbp) AS fee_income_gbp,SUM(IF(fee_gbp>0,transaction_amount_gbp,0)) AS fee_paying_value_gbp,
 SUM(processing_time_ms<=2000) AS transactions_within_sla,AVG(processing_time_ms*1e0) AS mean_processing_time_ms,
 MAX(IF(rn=FLOOR(pos),processing_time_ms,NULL))*(1-MOD(MAX(pos),1))
 + MAX(IF(rn=CEIL(pos),processing_time_ms,NULL))*MOD(MAX(pos),1) AS p95_processing_time_ms,
 SUM(alert_flag) AS alerts,SUM(confirmed_fraud) AS confirmed_fraud_count,
 SUM(alert_flag*confirmed_fraud) AS alerted_fraud_count,
 SUM((1-alert_flag)*confirmed_fraud) AS missed_fraud_count,
 SUM(IF(confirmed_fraud AND transaction_status='Completed',transaction_amount_gbp,0)) AS fraud_loss_gbp,
 SUM(IF(confirmed_fraud AND transaction_status IN ('Declined','Failed'),transaction_amount_gbp,0)) AS fraud_prevented_gbp,
 SUM(IF(confirmed_fraud AND transaction_status='Reversed',transaction_amount_gbp,0)) AS fraud_recovered_gbp
 FROM ranked
)
SELECT totals.*,completed*1e0/NULLIF(decided_transactions,0) AS success_rate,
 failed*1e0/NULLIF(decided_transactions,0) AS failure_rate,
 declined*1e0/NULLIF(decided_transactions,0) AS decline_rate,
 reversed*1e0/NULLIF(decided_transactions,0) AS reversal_rate,
 transactions_within_sla*1e0/NULLIF(transactions,0) AS sla_compliance,
 fee_income_gbp*1e4/NULLIF(fee_paying_value_gbp,0) AS fee_yield_bps,
 alerts*1e0/NULLIF(transactions,0) AS alert_rate,
 alerted_fraud_count*1e0/NULLIF(alerts,0) AS alert_precision,
 alerted_fraud_count*1e0/NULLIF(confirmed_fraud_count,0) AS fraud_detection_rate FROM totals
