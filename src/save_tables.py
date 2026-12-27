"""Turn plain rows into typed tables and save them to Unity Catalog."""
from __future__ import annotations

import re

import pyarrow as pa
import pyarrow.compute as pc

DATE = r"^\d{4}-\d{2}-\d{2}$"
TIME = r"^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}"
DECIMAL = r"^-?\d+\.\d+$"
NAME = re.compile(r"[a-z][a-z0-9_]*")


def typed(rows: list[dict], numbers: dict[str, str] | None = None) -> pa.Table:
    """Text that always holds a date or time becomes one. `numbers` names the columns that must be numbers."""
    numbers = numbers or {}
    make = {"FLOAT": float, "INTEGER": lambda v: int(float(v))}
    rows = [{k: (None if v in (None, "") else make[numbers[k]](v)) if k in numbers else v for k, v in r.items()} for r in rows]
    t = pa.Table.from_pylist(rows)
    for i, name in enumerate(t.column_names):
        col = t.column(i)
        if pa.types.is_null(col.type):
            t = t.set_column(i, name, col.cast(pa.string()))
            continue
        if not pa.types.is_string(col.type):
            continue
        blank = pc.if_else(pc.equal(col, ""), None, col)
        if blank.null_count == len(blank):
            continue
        elif pc.all(pc.match_substring_regex(blank, DATE)).as_py():
            t = t.set_column(i, name, blank.cast(pa.date32()))
        elif pc.all(pc.match_substring_regex(blank, TIME)).as_py():
            t = t.set_column(i, name, _times(blank))
        elif pc.all(pc.match_substring_regex(blank, DECIMAL)).as_py():
            t = t.set_column(i, name, blank.cast(pa.float64()))
    return t


def _times(col):
    import pandas as pd
    return pa.array(pd.to_datetime(col.to_pandas(), utc=True, format="ISO8601"), type=pa.timestamp("us", tz="UTC"))


def save(spark, tables: dict[str, pa.Table]) -> None:
    for name, table in tables.items():
        if not NAME.fullmatch(name):
            raise ValueError(f"table name not allowed: {name}")
        spark.createDataFrame(table).write.mode("overwrite").option("overwriteSchema", "true").saveAsTable(name)
        print(f"{name}: {table.num_rows} rows")
