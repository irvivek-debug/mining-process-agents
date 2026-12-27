"""Job task: run the simulators in a temporary folder and save every table to Unity Catalog."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

NAME = re.compile(r"[A-Za-z0-9_-]+")


def simulate(root: Path, work: Path) -> Path:
    """The simulators write next to themselves, so they only ever run on a copy."""
    shutil.copytree(root / "data", work / "data", ignore=shutil.ignore_patterns("*.parquet", "__pycache__"))
    data = work / "data"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(work), str(data / "generator")])}
    for args in (["telemetry.py"], ["haulage.py"], ["core_tables.py", str(data / "generated")]):
        subprocess.run([sys.executable, *args], cwd=data / "generator", env=env, check=True)
    return data


def read_tables(data: Path) -> dict:
    import pyarrow.parquet as pq
    from save_tables import typed
    schemas = json.loads((data / "profile" / "schemas.json").read_text())["schemas"]
    out = {}
    for f in sorted((data / "generated").glob("*.jsonl")):
        columns = schemas.get(f.stem, {}).get("columns", [])
        numbers = {c["name"]: c["type"] for c in columns if c["type"] in ("FLOAT", "INTEGER")}
        out[f.stem] = typed([json.loads(l) for l in f.read_text().splitlines() if l.strip()], numbers)
    for f in sorted((data / "generated").glob("*.parquet")):
        out[f.stem] = pq.read_table(f).replace_schema_metadata(None)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    for a in ("--catalog", "--schema", "--root"):
        ap.add_argument(a, required=True)
    a = ap.parse_args()
    if not (NAME.fullmatch(a.catalog) and NAME.fullmatch(a.schema)):
        raise SystemExit("catalog or schema name has characters that are not allowed")
    root = Path(a.root)
    sys.path.insert(0, str(root / "src"))
    from pyspark.sql import SparkSession
    from save_tables import save
    spark = SparkSession.builder.getOrCreate()
    spark.sql(f"USE CATALOG `{a.catalog}`")
    spark.sql(f"USE SCHEMA `{a.schema}`")
    with tempfile.TemporaryDirectory() as tmp:
        save(spark, read_tables(simulate(root, Path(tmp))))


if __name__ == "__main__":
    main()
