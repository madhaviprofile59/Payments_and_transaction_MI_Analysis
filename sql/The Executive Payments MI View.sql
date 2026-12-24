CREATE DATABASE IF NOT EXISTS payments_monitoring;
use payments_monitoring;

select * from accepted_payments;
select count(*) from accepted_payments;

select * from rejected_payments;
select count(*) from rejected_payments;

-- view 1
CREATE OR REPLACE VIEW payments_monitoring.vw_executive_payments_mi AS
SELECT
    month_start,
    payment_channel,
    transactions,
    decided_transactions,
    transaction_value_gbp,
    ROUND(100.0 * completed_count / NULLIF(decided_transactions, 0), 2)
        AS success_rate_pct,
    ROUND(100.0 * declined_count / NULLIF(decided_transactions, 0), 2)
        AS decline_rate_pct,
    ROUND(100.0 * failed_count / NULLIF(decided_transactions, 0), 2)
        AS failure_rate_pct,
    ROUND(100.0 * reversed_count / NULLIF(decided_transactions, 0), 2)
        AS reversal_rate_pct,
    fee_income_gbp,
    ROUND(100.0 * fee_income_gbp / NULLIF(transaction_value_gbp, 0), 2)
        AS fee_yield_pct,
    ROUND(100.0 * within_sla_count / NULLIF(measured_transactions, 0), 2)
        AS sla_compliance_pct,
    alerts,
    confirmed_fraud
FROM (
    SELECT
        CAST(DATE_FORMAT(transaction_date, '%Y-%m-01') AS DATE) AS month_start,
        payment_channel,
        COUNT(*) AS transactions,
        SUM(CASE
            WHEN transaction_status IN ('Completed', 'Declined', 'Failed', 'Reversed')
            THEN 1 ELSE 0
        END) AS decided_transactions,
        SUM(transaction_amount_gbp) AS transaction_value_gbp,
        SUM(CASE WHEN transaction_status = 'Completed' THEN 1 ELSE 0 END)
            AS completed_count,
        SUM(CASE WHEN transaction_status = 'Declined' THEN 1 ELSE 0 END)
            AS declined_count,
        SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END)
            AS failed_count,
        SUM(CASE WHEN transaction_status = 'Reversed' THEN 1 ELSE 0 END)
            AS reversed_count,
        SUM(fee_gbp) AS fee_income_gbp,
        COUNT(processing_time_ms) AS measured_transactions,
        SUM(CASE WHEN processing_time_ms <= 2000 THEN 1 ELSE 0 END)
            AS within_sla_count,
        SUM(CASE WHEN alert_flag = 1 THEN 1 ELSE 0 END) AS alerts,
        SUM(CASE WHEN confirmed_fraud = 1 THEN 1 ELSE 0 END) AS confirmed_fraud
    FROM payments_monitoring.accepted_payments
    GROUP BY
        CAST(DATE_FORMAT(transaction_date, '%Y-%m-01') AS DATE),
        payment_channel
) AS monthly_channel_totals;

select * from vw_executive_payments_mi;
SELECT COUNT(*) AS view_row_count
FROM vw_executive_payments_mi;

SELECT month_start,payment_channel, decline_rate_pct
FROM payments_monitoring.vw_executive_payments_mi
WHERE month_start = '2026-01-01';

SELECT
    '2026-01' AS report_month,
    COUNT(*) AS transactions,
    SUM(CASE WHEN transaction_status IN
        ('Completed', 'Declined', 'Failed', 'Reversed')
        THEN 1 ELSE 0 END) AS decided_transactions,
    SUM(CASE WHEN transaction_status = 'Declined'
        THEN 1 ELSE 0 END) AS declined_transactions,
    ROUND(100.0 * SUM(CASE WHEN transaction_status = 'Declined' THEN 1 ELSE 0 END)
        / NULLIF(SUM(CASE WHEN transaction_status IN
            ('Completed', 'Declined', 'Failed', 'Reversed')
            THEN 1 ELSE 0 END), 0),2) AS decline_rate_pct
FROM payments_monitoring.accepted_payments
WHERE transaction_date >= '2026-01-01'
  AND transaction_date < '2026-02-01';
  
  

