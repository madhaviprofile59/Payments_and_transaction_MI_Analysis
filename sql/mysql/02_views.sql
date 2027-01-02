USE payments_analysis;

CREATE OR REPLACE VIEW vw_executive_payments_mi AS
SELECT DATE_FORMAT(transaction_date,'%Y-%m') AS payment_month, payment_channel,
 COUNT(*) AS transactions, SUM(transaction_status<>'Pending') AS decided_transactions,
 SUM(transaction_amount_gbp) AS transaction_value_gbp,
 SUM(transaction_status='Completed')*1e0/NULLIF(SUM(transaction_status<>'Pending'),0) AS success_rate,
 SUM(transaction_status='Declined')*1e0/NULLIF(SUM(transaction_status<>'Pending'),0) AS decline_rate,
 SUM(transaction_status='Failed')*1e0/NULLIF(SUM(transaction_status<>'Pending'),0) AS failure_rate,
 SUM(transaction_status='Reversed')*1e0/NULLIF(SUM(transaction_status<>'Pending'),0) AS reversal_rate,
 SUM(fee_gbp) AS fee_income_gbp,
 SUM(fee_gbp)*10000*1e0/NULLIF(SUM(CASE WHEN fee_gbp>0 THEN transaction_amount_gbp ELSE 0 END),0) AS fee_yield_bps,
 SUM(processing_time_ms<=2000)*1e0/NULLIF(COUNT(*),0) AS sla_compliance,
 SUM(alert_flag) AS alerts, SUM(confirmed_fraud) AS confirmed_fraud
FROM transactions GROUP BY payment_month,payment_channel;

CREATE OR REPLACE VIEW vw_failure_decline_processing_sla AS
WITH ordered AS (
 SELECT payment_channel,failure_reason,transaction_status,transaction_amount_gbp,processing_time_ms,
 ROW_NUMBER() OVER w AS rn,
 1+0.95*(COUNT(*) OVER (PARTITION BY payment_channel,failure_reason)-1) AS pos
 FROM transactions WHERE transaction_status<>'Completed'
 WINDOW w AS (PARTITION BY payment_channel,failure_reason ORDER BY processing_time_ms,transaction_id)
)
SELECT payment_channel,failure_reason,COUNT(*) AS non_completed,
 SUM(transaction_status='Pending') AS pending,
 SUM(transaction_status='Failed') AS failed,
 SUM(IF(transaction_status='Failed',transaction_amount_gbp,0)) AS failed_value_gbp,
 SUM(transaction_status='Declined') AS declined,
 SUM(IF(transaction_status='Declined',transaction_amount_gbp,0)) AS declined_value_gbp,
 SUM(transaction_status='Reversed') AS reversed,
 SUM(IF(transaction_status='Reversed',transaction_amount_gbp,0)) AS reversed_value_gbp,
 COUNT(*)*1e0/NULLIF(SUM(COUNT(*)) OVER (),0) AS share_non_completed,
 AVG(processing_time_ms) AS mean_processing_time_ms,
 MAX(IF(rn=FLOOR(pos),processing_time_ms,NULL))*(1-MOD(MAX(pos),1))
 + MAX(IF(rn=CEIL(pos),processing_time_ms,NULL))*MOD(MAX(pos),1) AS p95_processing_time_ms,
 SUM(processing_time_ms>2000) AS sla_breaches
FROM ordered GROUP BY payment_channel,failure_reason;

CREATE OR REPLACE VIEW vw_monitoring_effectiveness_fraud AS
WITH cells AS (
 SELECT 'merchant_category' AS dimension_name,merchant_category AS dimension_value,
 alert_flag,confirmed_fraud,transaction_status,transaction_amount_gbp FROM transactions
 UNION ALL SELECT 'payment_channel',payment_channel,alert_flag,confirmed_fraud,transaction_status,transaction_amount_gbp FROM transactions
 UNION ALL SELECT 'customer_country',customer_country,alert_flag,confirmed_fraud,transaction_status,transaction_amount_gbp FROM transactions
 UNION ALL SELECT 'risk_band',CASE WHEN risk_score<20 THEN '00-19' WHEN risk_score<40 THEN '20-39'
 WHEN risk_score<60 THEN '40-59' WHEN risk_score<80 THEN '60-79' ELSE '80-100' END,
 alert_flag,confirmed_fraud,transaction_status,transaction_amount_gbp FROM transactions
)
SELECT dimension_name,dimension_value,COUNT(*) AS transactions,SUM(alert_flag) AS alerts,
 SUM(alert_flag)*1e0/NULLIF(COUNT(*),0) AS alert_rate,SUM(confirmed_fraud) AS confirmed_fraud,
 SUM(alert_flag*confirmed_fraud) AS detected,
 SUM(alert_flag*confirmed_fraud)*1e0/NULLIF(SUM(alert_flag),0) AS alert_precision,
 SUM(alert_flag*confirmed_fraud)*1e0/NULLIF(SUM(confirmed_fraud),0) AS fraud_detection_rate,
 SUM((1-alert_flag)*confirmed_fraud) AS missed_fraud,
 SUM(IF(confirmed_fraud AND transaction_status='Completed',transaction_amount_gbp,0)) AS fraud_loss_gbp,
 SUM(IF(confirmed_fraud AND transaction_status IN ('Declined','Failed'),transaction_amount_gbp,0)) AS fraud_prevented_gbp,
 SUM(IF(confirmed_fraud AND transaction_status='Reversed',transaction_amount_gbp,0)) AS fraud_recovered_gbp
FROM cells GROUP BY dimension_name,dimension_value;

CREATE OR REPLACE VIEW vw_daily_payments_sla_quality AS
WITH ordered AS (
 SELECT transaction_date,run_id,transaction_status,processing_time_ms,customer_id,failure_reason,transaction_amount_gbp,
 ROW_NUMBER() OVER (PARTITION BY transaction_date ORDER BY processing_time_ms,transaction_id) AS rn,
 1+0.95*(COUNT(*) OVER (PARTITION BY transaction_date)-1) AS pos
 FROM transactions
), daily AS (
 SELECT transaction_date,run_id,COUNT(*) AS transactions,SUM(transaction_status='Failed') AS failed,
 SUM(IF(transaction_status='Failed',transaction_amount_gbp,0)) AS failed_value_gbp,
 SUM(transaction_status='Failed')*1e0/NULLIF(SUM(transaction_status<>'Pending'),0) AS failure_rate,
 MAX(IF(rn=FLOOR(pos),processing_time_ms,NULL))*(1-MOD(MAX(pos),1))
 + MAX(IF(rn=CEIL(pos),processing_time_ms,NULL))*MOD(MAX(pos),1) AS p95_processing_time_ms,
 SUM(processing_time_ms<=2000)*1e0/NULLIF(COUNT(*),0) AS sla_compliance,
 SUM(customer_id='UNKNOWN')*1e0/NULLIF(COUNT(*),0) AS unknown_customer_share,
 SUM(IF(transaction_status IN ('Failed','Declined') AND failure_reason='Unknown',1,0))*1e0/
 NULLIF(SUM(transaction_status IN ('Failed','Declined')),0) AS unknown_reason_share
 FROM ordered GROUP BY transaction_date,run_id
), limits AS (
 SELECT daily.*,
 AVG(transactions) OVER w AS transactions_7d_avg,AVG(failure_rate) OVER w AS failure_rate_7d_avg,
 AVG(failure_rate) OVER ()+3*STDDEV_SAMP(failure_rate) OVER () AS failure_rate_limit,
 AVG(p95_processing_time_ms) OVER ()+3*STDDEV_SAMP(p95_processing_time_ms) OVER () AS p95_processing_time_ms_limit
 FROM daily WINDOW w AS (ORDER BY transaction_date RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW)
)
SELECT l.*,a.rejected_count,a.review_count,
 (COALESCE(l.failure_rate>l.failure_rate_limit,0) OR COALESCE(l.p95_processing_time_ms>l.p95_processing_time_ms_limit,0)) AS abnormal_day
FROM limits l JOIN load_audit a ON a.run_id=l.run_id;

