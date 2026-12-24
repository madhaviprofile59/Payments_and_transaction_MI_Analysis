-- view 2 : The Failure, Decline & Processing SLA View

CREATE OR REPLACE VIEW payments_monitoring.vw_failure_decline_processing_sla AS
WITH non_completed AS (
    SELECT
        payment_channel,
        COALESCE(NULLIF(TRIM(failure_reason), ''), 'Unknown') AS failure_reason,
        transaction_status,
        transaction_amount_gbp,
        processing_time_ms
    FROM payments_monitoring.accepted_payments
    WHERE transaction_status IN ('Failed', 'Declined', 'Reversed', 'Pending')
),
ordered_times AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY payment_channel, failure_reason
            ORDER BY processing_time_ms IS NULL, processing_time_ms
        ) AS time_position,
        1 + 0.95 * (
            COUNT(processing_time_ms) OVER (
                PARTITION BY payment_channel, failure_reason
            ) - 1
        ) AS p95_position
    FROM non_completed
),
group_totals AS (
    SELECT
        payment_channel,
        failure_reason,
        COUNT(*) AS non_completed_count,
        SUM(CASE WHEN transaction_status = 'Failed' THEN 1 ELSE 0 END)
            AS failed_count,
        SUM(CASE WHEN transaction_status = 'Failed'
                 THEN transaction_amount_gbp ELSE 0 END) AS failed_value_gbp,
        SUM(CASE WHEN transaction_status = 'Declined' THEN 1 ELSE 0 END)
            AS declined_count,
        SUM(CASE WHEN transaction_status = 'Declined'
                 THEN transaction_amount_gbp ELSE 0 END) AS declined_value_gbp,
        SUM(CASE WHEN transaction_status = 'Reversed' THEN 1 ELSE 0 END)
            AS reversed_count,
        SUM(CASE WHEN transaction_status = 'Reversed'
                 THEN transaction_amount_gbp ELSE 0 END) AS reversed_value_gbp,
        AVG(processing_time_ms) AS average_processing_time_ms,
        SUM(CASE WHEN processing_time_ms > 2000 THEN 1 ELSE 0 END)
            AS sla_breach_count,
        MAX(CASE WHEN time_position = FLOOR(p95_position)
                 THEN processing_time_ms END) AS lower_time,
        MAX(CASE WHEN time_position = CEIL(p95_position)
                 THEN processing_time_ms END) AS upper_time,
        MAX(p95_position - FLOOR(p95_position)) AS p95_fraction
    FROM ordered_times
    GROUP BY payment_channel, failure_reason
)
SELECT
    payment_channel,
    failure_reason,
    non_completed_count,
    failed_count,
    failed_value_gbp,
    declined_count,
    declined_value_gbp,
    reversed_count,
    reversed_value_gbp,
    100.0 * non_completed_count
        / NULLIF(SUM(non_completed_count) OVER (), 0) AS non_completed_share_pct,
    average_processing_time_ms,
    lower_time + p95_fraction * (upper_time - lower_time) AS p95_processing_time_ms,
    sla_breach_count
FROM group_totals;

select count(*) from vw_failure_decline_processing_sla;