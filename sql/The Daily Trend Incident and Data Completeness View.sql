-- View 4: The Daily Trend, Incident & Data Completeness View
CREATE OR REPLACE VIEW payments_monitoring.vw_daily_payments_sla_quality AS
WITH ranked_payments AS (
    SELECT
        run_id,
        DATE(transaction_date) AS transaction_day,
        transaction_status,
        customer_id,
        failure_reason,
        processing_time_ms,
        ROW_NUMBER() OVER (
            PARTITION BY run_id, DATE(transaction_date)
            ORDER BY processing_time_ms IS NULL, processing_time_ms
        ) AS time_position,
        1 + 0.95 * (
            COUNT(processing_time_ms) OVER (
                PARTITION BY run_id, DATE(transaction_date)
            ) - 1
        ) AS p95_position
    FROM payments_monitoring.accepted_payments
),
daily_totals AS (
    SELECT
        run_id,
        transaction_day,
        COUNT(*) AS transactions,
        SUM(CASE WHEN transaction_status <> 'Pending' THEN 1 ELSE 0 END)
            AS decided_transactions,
        SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END)
            AS failed_transactions,
        SUM(CASE WHEN processing_time_ms <= 2000 THEN 1 ELSE 0 END)
            AS within_sla_count,
        SUM(CASE WHEN UPPER(TRIM(customer_id)) = 'UNKNOWN' THEN 1 ELSE 0 END)
            AS unknown_customer_count,
        SUM(CASE WHEN transaction_status IN ('Failed', 'Declined')
                 THEN 1 ELSE 0 END) AS failed_or_declined_count,
        SUM(CASE WHEN transaction_status IN ('Failed', 'Declined')
                  AND UPPER(TRIM(failure_reason)) = 'UNKNOWN'
                 THEN 1 ELSE 0 END) AS unknown_reason_count,
        MAX(CASE WHEN time_position = FLOOR(p95_position)
                 THEN processing_time_ms END) AS p95_lower_ms,
        MAX(CASE WHEN time_position = CEIL(p95_position)
                 THEN processing_time_ms END) AS p95_upper_ms,
        MAX(p95_position - FLOOR(p95_position)) AS p95_fraction
    FROM ranked_payments
    GROUP BY run_id, transaction_day
),
daily_metrics AS (
    SELECT
        run_id,
        transaction_day,
        transactions,
        decided_transactions,
        failed_transactions,
        100.0 * failed_transactions / NULLIF(decided_transactions, 0)
            AS failure_rate_pct,
        p95_lower_ms + p95_fraction * (p95_upper_ms - p95_lower_ms)
            AS p95_processing_time_ms,
        100.0 * within_sla_count / NULLIF(transactions, 0)
            AS sla_compliance_pct,
        100.0 * unknown_customer_count / NULLIF(transactions, 0)
            AS unknown_customer_pct,
        100.0 * unknown_reason_count / NULLIF(failed_or_declined_count, 0)
            AS unknown_failure_reason_pct
    FROM daily_totals
),
daily_windows AS (
    SELECT
        daily_metrics.*,
        AVG(failure_rate_pct) OVER trailing_7_days
            AS failure_rate_rolling_7d_pct,
        COUNT(failure_rate_pct) OVER prior_7_days AS baseline_days,
        AVG(failure_rate_pct) OVER prior_7_days
            + 3 * STDDEV_POP(failure_rate_pct) OVER prior_7_days
            AS candidate_control_limit_pct
    FROM daily_metrics
    WINDOW
        trailing_7_days AS (
            PARTITION BY run_id ORDER BY transaction_day
            RANGE BETWEEN INTERVAL 6 DAY PRECEDING AND CURRENT ROW
        ),
        prior_7_days AS (
            PARTITION BY run_id ORDER BY transaction_day
            RANGE BETWEEN INTERVAL 7 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING
        )
)
SELECT
    daily.run_id,
    daily.transaction_day AS transaction_date,
    daily.transactions,
    daily.decided_transactions,
    daily.failed_transactions,
    daily.failure_rate_pct,
    daily.p95_processing_time_ms,
    daily.sla_compliance_pct,
    daily.failure_rate_rolling_7d_pct,
    daily.baseline_days,
    CASE WHEN daily.baseline_days = 7
         THEN daily.candidate_control_limit_pct END AS failure_rate_control_limit_pct,
    CASE
        WHEN daily.baseline_days < 7 OR daily.failure_rate_pct IS NULL THEN NULL
        WHEN daily.failure_rate_pct > daily.candidate_control_limit_pct THEN 1
        ELSE 0
    END AS abnormal_day_flag,
    daily.unknown_customer_pct,
    daily.unknown_failure_reason_pct,
    audit.rejected_row_count AS batch_rejected_rows,
    audit.review_row_count AS batch_review_rows
FROM daily_windows AS daily
LEFT JOIN payments_monitoring.load_audit AS audit
    ON daily.run_id = audit.run_id;
    
    
    SHOW TABLES FROM payments_monitoring LIKE '%audit%';
    
    CREATE TABLE IF NOT EXISTS payments_monitoring.load_audit (
    run_id VARCHAR(36) PRIMARY KEY,
    rejected_row_count BIGINT UNSIGNED NOT NULL,
    review_row_count BIGINT UNSIGNED NULL
);

INSERT INTO payments_monitoring.load_audit (
    run_id,
    rejected_row_count,
    review_row_count
)
SELECT
    rejected.run_id,
    COUNT(*),
    NULL
FROM payments_monitoring.rejected_payments AS rejected
LEFT JOIN payments_monitoring.load_audit AS audit
    ON rejected.run_id = audit.run_id
WHERE rejected.run_id IS NOT NULL
  AND audit.run_id IS NULL
GROUP BY rejected.run_id;

SELECT * FROM payments_monitoring.load_audit;

select count(*) from vw_daily_payments_sla_quality;