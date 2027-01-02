"""MySQL 8.0.16+ full refresh. Run from the project with Python and PyMySQL."""
import argparse
import csv
import hashlib
import io
import json
import math
import os
import re
import uuid
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

ROOT = Path(__file__).resolve().parent
SQL = ROOT / "sql/mysql"
ACCEPTED = "processed/accepted_payments.csv"
RAW = "raw/Payments_Transaction_Monitoring.csv"
DB = "payments_analysis"


def connection():
    user = os.getenv("PAYMENTS_USER", "root")
    password = os.getenv("PAYMENTS_PASSWORD")
    port = int(os.getenv("PAYMENTS_PORT", "3306"))
    if password is None:
        import tkinter as tk
        from tkinter.simpledialog import askstring
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        password = askstring("MySQL | payments_analysis",
                             f"Enter the local MySQL password for {user} on port {port}",
                             show="*", parent=root)
        root.destroy()
        if password is None:
            raise SystemExit("Cancelled before connecting")
    return pymysql.connect(host="127.0.0.1", port=port, user=user, password=password,
                           charset="utf8mb4", autocommit=True, cursorclass=DictCursor)


def sql(name):
    return (SQL / name).read_text(encoding="utf-8-sig")


def ident(name):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", name):
        raise ValueError("Invalid identifier")
    return f"`{name}`"


def read_files(manifest):
    inputs = {}
    for path, expected in {RAW: manifest["source_sha256"], **manifest["csv_sha256"]}.items():
        file = (ROOT / path).resolve()
        if not file.is_relative_to(ROOT) or file.suffix != ".csv":
            raise ValueError("Invalid manifest path")
        data = file.read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Checksum mismatch for {path}. Run Phase 1 verification.")
        reader = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""))
        header = next(reader)
        rows = list(reader)
        if any(len(row) != len(header) for row in rows):
            raise ValueError(f"CSV field count error in {path}")
        name = "payment_stage" if path == ACCEPTED else "csv_" + file.stem.lower()
        inputs[path] = (name, header, rows, expected)
    return inputs


def refresh(db):
    cur = db.cursor()
    run = str(uuid.uuid4())
    evidence, inventory = [], []
    staged = 0

    def row(query, params=None):
        cur.execute(query, params)
        return cur.fetchone()

    def scalar(query, params=None):
        return next(iter(row(query, params).values()))

    def check(name, expected, actual):
        if expected in ("", None) or actual is None:
            ok = expected in ("", None) and actual is None
        else:
            ok = math.isclose(float(expected), float(actual), abs_tol=1e-7, rel_tol=1e-12)
        evidence.append((run, name, str(expected), str(actual), ok))
        if not ok:
            raise ValueError(f"{name} expected {expected}, found {actual}")

    def reconcile(table):
        actual = row(sql("04_overall.sql").replace("FROM payment_stage", f"FROM {table}"))
        for metric, expected in summary.items():
            check(f"{table}.{metric}", expected, actual[metric])

    def save_checks():
        if evidence:
            cur.executemany("INSERT INTO validation_evidence VALUES (%s,%s,%s,%s,%s)", evidence)

    if scalar("SELECT GET_LOCK('payments_analysis.phase2', 5)") != 1:
        raise RuntimeError("A refresh is already running")
    try:
        cur.execute("SET SESSION sql_mode='STRICT_ALL_TABLES,ONLY_FULL_GROUP_BY,NO_ZERO_DATE,NO_ZERO_IN_DATE,ERROR_FOR_DIVISION_BY_ZERO,NO_ENGINE_SUBSTITUTION'")
        cur.execute("SET SESSION div_precision_increment=12")
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema=%s", (DB,))
        existing = {list(r.values())[0] for r in cur.fetchall()}
        if existing and not {"load_audit", "payment_stage", "transactions", "validation_evidence", "csv_inventory"} <= existing:
            raise RuntimeError("Existing schema is not managed by this loader. No data changed.")
        for statement in sql("01_schema.sql").split(";"):
            if statement.strip():
                cur.execute(statement)
        cur.execute("""INSERT INTO load_audit(run_id,source_filename,started_at,status)
                      VALUES (%s,%s,UTC_TIMESTAMP(6),'running')""", (run, ACCEPTED))
        print("Connected to MySQL", scalar("SELECT VERSION()"), "run", run, flush=True)
        try:
            manifest = json.loads((ROOT / "audit/phase1_run.json").read_text())
            audit = json.loads((ROOT / "audit/audit_file.json").read_text())
            counts = manifest["counts"]
            cur.execute("""UPDATE load_audit SET python_run_id=%s,input_count=%s,
                accepted_count=%s,rejected_count=%s,review_count=%s WHERE run_id=%s""",
                (manifest["run_id"],audit["row_count"],counts["accepted"],counts["rejected"],counts["review"],run))
            if audit["run_id"] != manifest["run_id"] or audit["status"] != "completed":
                raise ValueError("Phase 1 audit mismatch")
            inputs = read_files(manifest)
            check("input files", 25, len(inputs))
            check("source count", audit["row_count"], len(inputs[RAW][2]))
            check("split", audit["row_count"], sum(counts.values()))
            for outcome, number in counts.items():
                path = ACCEPTED if outcome == "accepted" else f"{outcome}/{outcome}_payments.csv"
                check(outcome, number, len(inputs[path][2]))
            _, fields, records, _ = inputs["reports/mi_summary/mi_overall_summary.csv"]
            check("summary rows", 1, len(records))
            summary = dict(zip(fields, records[0]))
            check("KPI count", 30, len(summary))
            # DDL must finish before MySQL starts the transactional data refresh.
            for table, header, _, _ in inputs.values():
                if table != "payment_stage":
                    columns = ",".join(ident(field)+" TEXT" for field in header)
                    cur.execute(f"CREATE TABLE IF NOT EXISTS {ident(table)} ({columns}) ENGINE=InnoDB")
            for statement in sql("02_views.sql").split(";"):
                if statement.strip():
                    cur.execute(statement)
            db.begin()
            for path, (table, header, rows, sha) in inputs.items():
                fields = header.copy()
                if path == ACCEPTED:
                    fields.append("run_id")
                    rows = [tuple(value or None for value in record)+(run,) for record in rows]
                cur.execute(f"DELETE FROM {ident(table)}")
                insert = f"INSERT INTO {ident(table)} ({','.join(map(ident,fields))}) VALUES ({','.join(['%s']*len(fields))})"
                for offset in range(0, len(rows), 1500):
                    cur.executemany(insert, rows[offset:offset+1500])
                actual = scalar(f"SELECT COUNT(*) FROM {ident(table)}")
                if path == ACCEPTED:
                    staged = actual
                check("rows "+table, len(rows), actual)
                inventory.append((run,path,table,actual,sha))
            cur.executemany("INSERT INTO csv_inventory VALUES (%s,%s,%s,%s,%s)", inventory)
            for name, value in row(sql("03_validation.sql")).items():
                check(name, counts["accepted"] if name=="staged" else 0, value)
            check("unique source rows", audit["row_count"], scalar("""
                SELECT COUNT(DISTINCT source_row) FROM (
                  SELECT source_row FROM payment_stage UNION ALL
                  SELECT CAST(source_row AS UNSIGNED) FROM csv_rejected_payments UNION ALL
                  SELECT CAST(source_row AS UNSIGNED) FROM csv_review_payments
                ) s WHERE source_row BETWEEN 2 AND %s""", (audit["row_count"]+1,)))
            reconcile("payment_stage")
            print("Staging validated", staged, flush=True)
            cur.execute("DELETE FROM transactions")
            cur.execute("INSERT INTO transactions SELECT * FROM payment_stage")
            final = scalar("SELECT COUNT(*) FROM transactions")
            check("promotion", staged, final)
            reconcile("transactions")
            check("monthly channel volume", final, scalar("SELECT SUM(transactions) FROM vw_executive_payments_mi"))
            check("noncompleted volume", final-int(summary["completed"]),
                  scalar("SELECT SUM(non_completed) FROM vw_failure_decline_processing_sla"))
            for field in ["transactions","alerts","confirmed_fraud","missed_fraud","fraud_loss_gbp","fraud_prevented_gbp","fraud_recovered_gbp"]:
                expected = summary[{"confirmed_fraud":"confirmed_fraud_count","missed_fraud":"missed_fraud_count"}.get(field,field)]
                check("fraud breakdown "+field, 4*float(expected),
                      scalar(f"SELECT SUM({field}) FROM vw_monitoring_effectiveness_fraud"))
            cur.execute("SELECT * FROM vw_daily_payments_sla_quality")
            daily = {str(r["transaction_date"]): r for r in cur.fetchall()}
            _, fields, rows, _ = inputs["reports/statistical_analysis/daily_control_limits.csv"]
            check("daily count", len(rows), len(daily))
            for values in rows:
                ref = dict(zip(fields, values))
                day = ref["day"]
                for field in ("transactions","failed","failure_rate","failed_value_gbp",
                              "p95_processing_time_ms","failure_rate_limit","p95_processing_time_ms_limit"):
                    check(day+" "+field, ref[field], daily[day][field])
                check(day+" incident", ref["incident"]=="True", daily[day]["abnormal_day"])
            save_checks()
            cur.execute("""UPDATE load_audit SET status='passed',staged_count=%s,final_count=%s,
                           ended_at=UTC_TIMESTAMP(6) WHERE run_id=%s""",(staged,final,run))
            db.commit()
            print(f"Committed {final} payments, {len(inventory)} CSVs and {len(evidence)} checks", flush=True)
        except BaseException as exc:
            db.rollback()
            cur.execute("""UPDATE load_audit SET status='failed',staged_count=%s,final_count=(SELECT COUNT(*) FROM transactions),
                           ended_at=UTC_TIMESTAMP(6),error_message=%s WHERE run_id=%s""",(staged,str(exc)[:500],run))
            save_checks()
            raise
    finally:
        cur.execute("SELECT RELEASE_LOCK('payments_analysis.phase2')")
        cur.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true", help="repeat the full refresh to verify rerun safety")
    options = parser.parse_args()
    with connection() as db:
        refresh(db)
        if options.verify:
            refresh(db)
        with db.cursor() as cur:
            cur.execute("SELECT transaction_date,failed,failed_value_gbp FROM vw_daily_payments_sla_quality WHERE abnormal_day=1")
            print("Abnormal days",cur.fetchall())
            cur.execute("SELECT status,input_count,accepted_count,rejected_count,review_count,staged_count,final_count FROM load_audit ORDER BY started_at DESC LIMIT 2")
            print(cur.fetchall())
