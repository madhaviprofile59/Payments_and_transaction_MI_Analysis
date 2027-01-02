USE payments_analysis;

SELECT * FROM load_audit ORDER BY started_at DESC LIMIT 10;
SET @latest_run = (SELECT run_id FROM load_audit WHERE status='passed' ORDER BY ended_at DESC LIMIT 1);
SELECT filename, table_name, row_count, sha256 FROM csv_inventory WHERE run_id=@latest_run ORDER BY filename;
SELECT run_id,passed,COUNT(*) AS checks_run FROM validation_evidence GROUP BY run_id,passed;
SELECT * FROM validation_evidence WHERE passed=0;
SELECT COUNT(*) AS total,COUNT(DISTINCT transaction_id) AS unique_transactions FROM transactions;
SELECT * FROM vw_executive_payments_mi ORDER BY payment_month,payment_channel;
SELECT * FROM vw_failure_decline_processing_sla ORDER BY non_completed DESC;
SELECT * FROM vw_monitoring_effectiveness_fraud ORDER BY dimension_name,dimension_value;
SELECT * FROM vw_daily_payments_sla_quality WHERE abnormal_day=1 ORDER BY transaction_date;
