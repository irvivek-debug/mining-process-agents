"""Job task: run the checks, save the results, and open a proposal where a decision is needed."""
from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

NAME = re.compile(r"[A-Za-z0-9_-]+")
MODEL = re.compile(r"[A-Za-z0-9_.-]*")


def sql_args(params: dict) -> dict:
    from pyspark.sql import functions as F
    return {k: F.array(*[F.lit(x) for x in v]) if isinstance(v, list) else v for k, v in params.items()}


def ask_model(spark, model: str, text: str) -> str | None:
    """Returns None on any model error, so a model outage never stops a check."""
    try:
        row = spark.sql(f"SELECT ai_query('{model}', :p, failOnError => false) AS r", args={"p": text}).first()
        if row.r["errorMessage"]:
            print("model error:", row.r["errorMessage"])
        return row.r["response"]
    except Exception as e:  # the check result matters more than its wording
        print("model call failed:", type(e).__name__, str(e)[:300])
        return None


def run(spark, checks, model: str = "", only: str = "") -> int:
    from checks import choose_summary, flagged, prompt
    run_id, failures = uuid.uuid4().hex, 0
    for c in checks:
        if only and c.check_id != only:
            continue
        now = datetime.now(timezone.utc)
        try:
            rows = [r.asDict() for r in spark.sql(c.sql, args=sql_args(c.params)).collect()]
            hits = flagged(rows, c.flag)
            text = ask_model(spark, model, prompt(c, rows)) if model and rows else None
            summary, source = choose_summary(c, rows, hits, text)
            status, error = ("ok" if rows else "no data"), None
        except Exception as e:  # one broken check must not hide the others
            rows, hits, summary, source, status, error = [], [], "The check did not run.", "fixed text", "error", str(e)[:2000]
            failures += 1
        spark.createDataFrame(
            [(run_id, c.check_id, c.area, c.owner_role, c.question, now, status, len(rows), json.dumps(rows[:200], default=str), summary, source, c.guard, error)],
            "run_id string, check_id string, area string, owner_role string, question string, run_at timestamp, status string, row_count int, facts string, summary string, summary_source string, caution string, error string",
        ).write.mode("append").saveAsTable("check_results")
        if hits:
            # One open proposal for each check: a rerun with the same evidence adds nothing.
            evidence = json.dumps(hits[:200], default=str, sort_keys=True)
            spark.createDataFrame(
                [(uuid.uuid4().hex, run_id, c.check_id, c.owner_role, c.action, evidence, len(hits), now)],
                "proposal_id string, run_id string, check_id string, owner_role string, action string, evidence string, row_count int, created_at timestamp",
            ).createOrReplaceTempView("new_proposal")
            spark.sql("""INSERT INTO proposals SELECT n.* FROM new_proposal n
                         LEFT ANTI JOIN proposals p ON p.check_id = n.check_id AND p.evidence = n.evidence""")
        print(f"{c.check_id}: {status}, {len(rows)} rows, {len(hits)} for decision")
    return failures


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--catalog", "--schema", "--root"):
        ap.add_argument(a, required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    if not (NAME.fullmatch(a.catalog) and NAME.fullmatch(a.schema) and MODEL.fullmatch(a.model)):
        raise SystemExit("catalog, schema or model name has characters that are not allowed")
    sys.path.insert(0, str(Path(a.root) / "src"))
    from checks import load_checks
    from pyspark.sql import SparkSession
    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"USE CATALOG `{a.catalog}`")
    spark.sql(f"USE SCHEMA `{a.schema}`")
    checks = load_checks(Path(a.root))
    if a.only and a.only not in {c.check_id for c in checks}:
        raise SystemExit(f"no check named {a.only}")
    failures = run(spark, checks, a.model, a.only)
    if failures:
        raise SystemExit(f"{failures} checks did not run. See check_results where status is 'error'.")


if __name__ == "__main__":
    main()
