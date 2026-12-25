"""Run the five Python notebooks in clean directories and verify before publishing."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import nbformat
import pandas as pd

ROOT = Path(__file__).resolve().parent
SOURCE = Path("raw/Payments_Transaction_Monitoring.csv")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(folder):
    (folder / "raw").mkdir(parents=True)
    shutil.copyfile(ROOT / SOURCE, folder / SOURCE)
    previous = Path.cwd()
    try:
        os.chdir(folder)
        for i in range(1, 6):
            notebook, = (ROOT / "python").glob(f"{i:02d}_*.ipynb")
            print(notebook.name, flush=True)
            book = nbformat.read(notebook, 4)
            nbformat.validate(book)
            scope = {"__name__": "__main__"}
            for index, cell in enumerate(book.cells):
                if cell.cell_type == "code":
                    exec(compile(cell.source, f"{notebook.name} cell {index}", "exec"), scope)
    finally:
        os.chdir(previous)

    audit = json.loads((folder / "audit/audit_file.json").read_text(encoding="utf-8"))
    assert audit["status"] == "completed" and audit["column_count"] == 14
    assert audit["row_count"] == 50_000
    accepted = pd.read_csv(folder / "processed/accepted_payments.csv", keep_default_na=False)
    rejected = pd.read_csv(folder / "rejected/rejected_payments.csv", keep_default_na=False)
    review = pd.read_csv(folder / "review/review_payments.csv", keep_default_na=False)
    assert accepted.transaction_id.is_unique
    assert set(accepted.payment_channel) <= {
        "Card Online", "Card Present", "Mobile Wallet", "Bank Transfer", "Direct Debit"
    }
    assert accepted.transaction_amount_gbp.between(0, 50000).all()
    assert not (accepted.transaction_status.eq("Completed") & accepted.failure_reason.ne("")).any()
    assert rejected.reason_code.ne("").all() and review.reason_code.ne("").all()
    rows = pd.concat([frame.source_row for frame in (accepted, rejected, review)])
    assert sorted(rows) == list(range(2, 50002))
    assert digest(folder / SOURCE) == digest(ROOT / SOURCE)
    files = {str(p.relative_to(folder).as_posix()): digest(p)
             for p in sorted(folder.rglob("*.csv")) if p != folder / SOURCE}
    counts = dict(accepted=len(accepted), rejected=len(rejected), review=len(review))
    return files, counts, audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="repeat and compare every CSV")
    args = parser.parse_args()
    if not __debug__:
        raise RuntimeError("Validation requires Python assertions. Disable optimization.")
    source_hash = digest(ROOT / SOURCE)
    with TemporaryDirectory() as tmp:
        first = Path(tmp) / "first"
        files, counts, audit = run(first)
        if args.verify:
            other, _, _ = run(Path(tmp) / "second")
            if files != other:
                raise ValueError("CSV outputs differed between runs. No reports published.")
        assert digest(ROOT / SOURCE) == source_hash
        for name in [*files, "audit/audit_file.json"]:
            target = ROOT / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(first / name, target)
        assert all(digest(ROOT / name) == expected for name, expected in files.items())
        log = dict(run_id=audit["run_id"], source_sha256=source_hash,
                   counts=counts, verified_twice=args.verify, csv_sha256=files)
        (ROOT / "audit/phase1_run.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        print(counts, f"Published {len(files)} CSVs. Verified twice: {args.verify}")


if __name__ == "__main__":
    main()
