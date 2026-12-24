-- View 3: The Monitoring Effectiveness & Fraud View

CREATE OR REPLACE VIEW payments_monitoring.vw_monitoring_effectiveness_fraud AS
WITH payments AS (
    SELECT
        merchant_category,
        payment_channel,
        customer_country,
        transaction_status,
        transaction_amount_gbp,
        alert_flag,
        confirmed_fraud,
        CASE
            WHEN risk_score IS NULL OR risk_score < 0 OR risk_score > 100
                THEN 'Unknown'
            WHEN risk_score < 20 THEN '0 to <20'
            WHEN risk_score < 40 THEN '20 to <40'
            WHEN risk_score < 60 THEN '40 to <60'
            WHEN risk_score < 80 THEN '60 to <80'
            ELSE '80 to 100'
        END AS risk_score_band
    FROM payments_monitoring.accepted_payments
),
breakdowns AS (
    SELECT 'merchant_category' AS dimension_name,
           merchant_category AS dimension_value,
           transaction_status, transaction_amount_gbp, alert_flag, confirmed_fraud
    FROM payments
    UNION ALL
    SELECT 'payment_channel', payment_channel,
           transaction_status, transaction_amount_gbp, alert_flag, confirmed_fraud
    FROM payments
    UNION ALL
    SELECT 'customer_country', customer_country,
           transaction_status, transaction_amount_gbp, alert_flag, confirmed_fraud
    FROM payments
    UNION ALL
    SELECT 'risk_score_band', risk_score_band,
           transaction_status, transaction_amount_gbp, alert_flag, confirmed_fraud
    FROM payments
),
totals AS (
    SELECT
        dimension_name,
        COALESCE(NULLIF(TRIM(dimension_value), ''), 'Unknown') AS dimension_value,
        COUNT(*) AS transaction_count,
        SUM(CASE WHEN alert_flag = 1 THEN 1 ELSE 0 END) AS alert_count,
        SUM(CASE WHEN confirmed_fraud = 1 THEN 1 ELSE 0 END) AS confirmed_fraud_count,
        SUM(CASE WHEN confirmed_fraud = 1 AND alert_flag = 1
                 THEN 1 ELSE 0 END) AS alerted_fraud_count,
        SUM(CASE WHEN confirmed_fraud = 1 AND alert_flag = 0
                 THEN 1 ELSE 0 END) AS missed_fraud_count,
        SUM(CASE WHEN confirmed_fraud = 1 AND transaction_status = 'Completed'
                 THEN transaction_amount_gbp ELSE 0 END) AS fraud_loss_gbp,
        SUM(CASE WHEN confirmed_fraud = 1 AND transaction_status IN ('Declined', 'Failed')
                 THEN transaction_amount_gbp ELSE 0 END) AS fraud_prevented_gbp,
        SUM(CASE WHEN confirmed_fraud = 1 AND transaction_status = 'Reversed'
                 THEN transaction_amount_gbp ELSE 0 END) AS fraud_recovered_gbp
    FROM breakdowns
    GROUP BY dimension_name, COALESCE(NULLIF(TRIM(dimension_value), ''), 'Unknown')
)
SELECT
    dimension_name,
    dimension_value,
    transaction_count,
    alert_count,
    100.0 * alert_count / NULLIF(transaction_count, 0) AS alert_rate_pct,
    confirmed_fraud_count,
    alerted_fraud_count,
    100.0 * alerted_fraud_count / NULLIF(alert_count, 0) AS alert_precision_pct,
    100.0 * alerted_fraud_count / NULLIF(confirmed_fraud_count, 0)
        AS fraud_detection_rate_pct,
    missed_fraud_count,
    fraud_loss_gbp,
    fraud_prevented_gbp,
    fraud_recovered_gbp
FROM totals;

SELECT *
FROM payments_monitoring.vw_monitoring_effectiveness_fraud
WHERE dimension_name = 'payment_channel'
ORDER BY alert_count DESC;

select count(*) from vw_monitoring_effectiveness_fraud;