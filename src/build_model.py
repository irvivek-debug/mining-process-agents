"""Job task: create the views, functions, metric views and working tables, then test the data."""
from __future__ import annotations

import argparse
import re
from pathlib import Path

import yaml

NAME = re.compile(r"[A-Za-z0-9_-]+")


def statements(text: str) -> list[str]:
    lines = [l for l in text.splitlines() if not l.strip().startswith("--")]
    return [s.strip() for s in "\n".join(lines).split(";\n") if s.strip().rstrip(";")]


def metric_view_ddl(name: str, body: dict, catalog: str, schema: str) -> str:
    body = {"version": 1.1, **body, "source": f"{catalog}.{schema}.{body['source']}"}
    text = yaml.safe_dump(body, sort_keys=False, allow_unicode=True)
    return f"CREATE OR REPLACE VIEW `{name}`\nWITH METRICS\nLANGUAGE YAML\nAS $$\n{text}$$"


def data_faults(spark, rules: dict) -> list[str]:
    """Every table needs rows, and every key must find its partner. A join that finds nothing raises no error by itself."""
    faults = [f"{t}: no rows" for t in rules["must_have_rows"] if spark.table(t).limit(1).count() == 0]
    for k in rules["keys"]:
        (ct, cc), (pt, pc) = k["child"].split("."), k["parent"].split(".")
        n = spark.sql(f"SELECT count(*) AS n FROM {ct} c LEFT ANTI JOIN {pt} p ON c.{cc} = p.{pc} WHERE c.{cc} IS NOT NULL").first().n
        if n:
            faults.append(f"{k['child']}: {n} rows with no match in {k['parent']}")
    return faults


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--catalog", "--schema", "--root"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    if not (NAME.fullmatch(a.catalog) and NAME.fullmatch(a.schema)):
        raise SystemExit("catalog or schema name has characters that are not allowed")
    from pyspark.sql import SparkSession
    spark, sql = SparkSession.builder.getOrCreate(), Path(a.root) / "sql"
    spark.sql(f"USE CATALOG `{a.catalog}`")
    spark.sql(f"USE SCHEMA `{a.schema}`")
    faults = data_faults(spark, yaml.safe_load((sql / "data_rules.yaml").read_text()))
    if faults:
        raise SystemExit("Data tests failed:\n" + "\n".join(faults))
    for f in ("views.sql", "functions.sql", "working_tables.sql"):
        for s in statements((sql / f).read_text()):
            spark.sql(s)
    for name, body in yaml.safe_load((sql / "metric_views.yaml").read_text()).items():
        spark.sql(metric_view_ddl(name, body, a.catalog, a.schema))
        print("metric view:", name)


if __name__ == "__main__":
    main()
