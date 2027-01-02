SELECT COUNT(*) AS staged,
 COUNT(*)-COUNT(DISTINCT transaction_id) AS duplicate_or_null_ids,
 COUNT(*)-COUNT(DISTINCT source_row) AS duplicate_or_null_source,
 SUM(transaction_date IS NULL OR COALESCE(TRIM(transaction_id),'')='' OR
     COALESCE(TRIM(customer_id),'')='' OR COALESCE(TRIM(customer_country),'')='' OR
     COALESCE(TRIM(merchant_category),'')='' OR payment_channel IS NULL OR transaction_status IS NULL OR
     transaction_amount_gbp IS NULL OR fee_gbp IS NULL OR risk_score IS NULL OR processing_time_ms IS NULL OR
     alert_flag IS NULL OR confirmed_fraud IS NULL OR missing_customer_flag IS NULL OR missing_reason_flag IS NULL) AS missing_required,
 SUM(payment_channel NOT IN ('Card Online','Card Present','Mobile Wallet','Direct Debit','Bank Transfer')
    OR transaction_status NOT IN ('Completed','Declined','Failed','Reversed','Pending')) AS invalid_category,
 SUM(transaction_amount_gbp<=0 OR transaction_amount_gbp>50000 OR fee_gbp<0 OR processing_time_ms<0
     OR risk_score NOT BETWEEN 0 AND 100 OR alert_flag NOT IN (0,1) OR confirmed_fraud NOT IN (0,1)
     OR missing_customer_flag NOT IN (0,1) OR missing_reason_flag NOT IN (0,1)) AS invalid_range,
 SUM((transaction_status IN ('Completed','Pending') AND failure_reason IS NOT NULL)
    OR (transaction_status IN ('Failed','Declined','Reversed') AND COALESCE(TRIM(failure_reason),'')='')
    OR (missing_reason_flag=1 AND (transaction_status NOT IN ('Failed','Declined') OR failure_reason<>'Unknown'))
    OR (missing_customer_flag=1 AND customer_id<>'UNKNOWN')) AS inconsistent_rules
FROM payment_stage
