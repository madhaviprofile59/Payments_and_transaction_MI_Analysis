CREATE DATABASE IF NOT EXISTS payments_analysis CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_bin;
USE payments_analysis;

CREATE TABLE IF NOT EXISTS load_audit (
  run_id CHAR(36) PRIMARY KEY, python_run_id CHAR(36), source_filename VARCHAR(255) NOT NULL,
  started_at DATETIME(6) NOT NULL, ended_at DATETIME(6),
  input_count INT, accepted_count INT, rejected_count INT, review_count INT,
  staged_count INT DEFAULT 0, final_count INT, status ENUM('running','passed','failed') NOT NULL,
  error_message VARCHAR(500)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS validation_evidence (
  run_id CHAR(36) NOT NULL, check_name VARCHAR(160) NOT NULL, expected VARCHAR(255),
  actual VARCHAR(255), passed BOOLEAN NOT NULL,
  PRIMARY KEY(run_id,check_name), FOREIGN KEY(run_id) REFERENCES load_audit(run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS csv_inventory (
  run_id CHAR(36) NOT NULL, filename VARCHAR(200) NOT NULL, table_name VARCHAR(64) NOT NULL,
  row_count INT NOT NULL, sha256 CHAR(64) NOT NULL,
  PRIMARY KEY(run_id,filename), FOREIGN KEY(run_id) REFERENCES load_audit(run_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS payment_stage (
  transaction_id VARCHAR(64), transaction_date DATE, customer_id VARCHAR(64),
  payment_channel VARCHAR(40), merchant_category VARCHAR(100),
  transaction_amount_gbp DECIMAL(18,2), transaction_status VARCHAR(20),
  failure_reason VARCHAR(150), processing_time_ms INT, risk_score SMALLINT,
  alert_flag SMALLINT, confirmed_fraud SMALLINT, fee_gbp DECIMAL(18,2),
  customer_country VARCHAR(100), source_row INT, missing_customer_flag SMALLINT,
  missing_reason_flag SMALLINT, run_id CHAR(36) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS transactions (
  transaction_id VARCHAR(64) NOT NULL PRIMARY KEY CHECK (TRIM(transaction_id)<>''),
  transaction_date DATE NOT NULL, customer_id VARCHAR(64) NOT NULL,
  payment_channel VARCHAR(40) NOT NULL CHECK(payment_channel IN
    ('Bank Transfer','Card Online','Card Present','Direct Debit','Mobile Wallet')),
  merchant_category VARCHAR(100) NOT NULL,
  transaction_amount_gbp DECIMAL(18,2) NOT NULL CHECK(transaction_amount_gbp>0 AND transaction_amount_gbp<=50000),
  transaction_status VARCHAR(20) NOT NULL CHECK(transaction_status IN
    ('Completed','Failed','Declined','Reversed','Pending')),
  failure_reason VARCHAR(150), processing_time_ms INT NOT NULL CHECK(processing_time_ms>=0),
  risk_score TINYINT NOT NULL CHECK(risk_score BETWEEN 0 AND 100),
  alert_flag TINYINT NOT NULL CHECK(alert_flag IN (0,1)),
  confirmed_fraud TINYINT NOT NULL CHECK(confirmed_fraud IN (0,1)),
  fee_gbp DECIMAL(18,2) NOT NULL CHECK(fee_gbp>=0), customer_country VARCHAR(100) NOT NULL,
  source_row INT NOT NULL UNIQUE, missing_customer_flag TINYINT NOT NULL CHECK(missing_customer_flag IN (0,1)),
  missing_reason_flag TINYINT NOT NULL CHECK(missing_reason_flag IN (0,1)),
  run_id CHAR(36) NOT NULL, FOREIGN KEY(run_id) REFERENCES load_audit(run_id),
  CHECK ((transaction_status IN ('Completed','Pending') AND failure_reason IS NULL)
      OR (transaction_status IN ('Failed','Declined','Reversed') AND COALESCE(TRIM(failure_reason),'')<>'')),
  INDEX ix_daily(transaction_date,processing_time_ms), INDEX ix_channel(payment_channel,transaction_status)
) ENGINE=InnoDB;
