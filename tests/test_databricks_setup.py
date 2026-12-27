"""Checks on the Databricks setup that need no workspace. The Spark part runs only where pyspark and Java are installed."""
import json
import os
import re
import sys
import tempfile
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import build_model  # noqa: E402
import checks  # noqa: E402
import run_checks  # noqa: E402

CHECKS = checks.load_checks(ROOT)
METRICS = yaml.safe_load((ROOT / "sql" / "metric_views.yaml").read_text())
SPACES = sorted((ROOT / "genie" / "resources").glob("*.yml"))


def test_every_decision_names_a_real_check():
    owners = yaml.safe_load((ROOT / "method" / "owners.yaml").read_text())
    known = {c.check_id for c in CHECKS}
    for pack, owner in owners.items():
        for driver in owner["decisions"]:
            assert f"{pack}/{driver}" in known


def test_check_sql_only_reads():
    for c in CHECKS:
        assert not re.search(r"\b(insert|update|delete|merge|drop|create|alter|grant)\b", re.sub(r"--.*", "", c.sql), re.I), c.check_id


def test_model_text_with_an_unknown_number_is_thrown_away():
    c = next(c for c in CHECKS if c.flag)
    rows = [{"a": 1234.5, "b": 7}]
    assert checks.choose_summary(c, rows, [], "The total is 1,234.5 over 7 items.")[1] == "model"
    assert checks.choose_summary(c, rows, [], "The total is 1,300 over 7 items.")[1] == "fixed text"
    assert checks.choose_summary(c, [], [], "All good.")[1] == "fixed text"


def test_missing_values_are_not_flagged_and_empty_is_not_zero():
    c = next(c for c in CHECKS if c.flag)
    assert checks.flagged([{c.flag["column"]: None}], c.flag) == []
    assert "gap" in checks.plain_summary(c, [], [])


def _ids(node):
    if isinstance(node, dict):
        if "id" in node:
            yield node["id"]
        for v in node.values():
            yield from _ids(v)
    elif isinstance(node, list):
        for v in node:
            yield from _ids(v)


@pytest.mark.parametrize("path", SPACES, ids=lambda p: p.stem)
def test_genie_agent_follows_the_payload_rules(path):
    (space,) = yaml.safe_load(path.read_text())["resources"]["genie_spaces"].values()
    body = space["serialized_space"]
    ids = list(_ids(body))
    assert len(ids) == len(set(ids)) and all(re.fullmatch(r"[0-9a-f]{32}", i) for i in ids)
    for group in (body["config"]["sample_questions"], body["instructions"]["example_question_sqls"], body["benchmarks"]["questions"]):
        assert group == sorted(group, key=lambda x: x["id"])
    names = [t["identifier"].split(".")[-1] for t in body["data_sources"]["tables"] + body["data_sources"]["metric_views"]]
    views = set(re.findall(r"VIEW (\w+)", (ROOT / "sql" / "views.sql").read_text()))
    assert set(names) <= views | set(METRICS)  # never a raw table, so personal data stays out
    assert len(body["instructions"]["text_instructions"]) == 1


def test_the_job_cannot_approve_its_own_proposal():
    grants = (ROOT / "sql" / "grants.sql").read_text()
    assert not re.search(r"GRANT[^;]*MODIFY[^;]*(decisions|SCHEMA)[^;]*`runner`", grants)


def test_bundle_has_no_default_catalog_and_no_cluster():
    for f in (ROOT / "databricks.yml", ROOT / "genie" / "databricks.yml"):
        assert "default" not in yaml.safe_load(f.read_text())["variables"]["catalog"]
    for f in (ROOT / "resources").glob("*.yml"):
        assert "cluster" not in f.read_text()


def expand(expr: str, measures: dict) -> str:
    return re.sub(r"MEASURE\((\w+)\)", lambda m: f"({expand(measures[m[1]], measures)})", expr)


def local_sql(sql: str, name: str) -> str:
    """Plain Spark has no metric views, so spell the measures out and run the same query on the source."""
    body = METRICS[name]
    measures = {m["name"]: m["expr"] for m in body["measures"]}
    sql = expand(sql.replace("${var.catalog}.${var.schema}.", ""), measures)
    dims = ", ".join(f"{d['expr']} AS {d['name']}" for d in body["dimensions"])
    # `src` keeps the raw columns, so rename dimensions that would clash with them.
    return re.sub(rf"FROM {name}\b", f"FROM (SELECT *, {dims} FROM (SELECT * FROM {body['source']}))", sql)


@pytest.fixture(scope="module")
def spark():
    pyspark = pytest.importorskip("pyspark.sql")
    os.environ["PYSPARK_PYTHON"] = sys.executable
    import load_data
    import save_tables
    with tempfile.TemporaryDirectory() as tmp:
        try:
            s = (pyspark.SparkSession.builder.master("local[4]").config("spark.ui.enabled", "false")
                 .config("spark.sql.warehouse.dir", tmp + "/wh").config("spark.sql.session.timeZone", "UTC")
                 .config("spark.sql.shuffle.partitions", "4").getOrCreate())
        except Exception as e:
            pytest.skip(f"Spark did not start: {e}")
        s.sparkContext.setLogLevel("ERROR")
        save_tables.save(s, load_data.read_tables(load_data.simulate(ROOT, Path(tmp) / "work")))
        for f in ("views.sql", "functions.sql", "working_tables.sql"):
            for q in build_model.statements((ROOT / "sql" / f).read_text()):
                s.sql(q)
        yield s
        s.stop()


def test_tables_have_rows_and_keys_match(spark):
    assert build_model.data_faults(spark, yaml.safe_load((ROOT / "sql" / "data_rules.yaml").read_text())) == []


def test_every_check_runs_and_a_rerun_adds_no_second_proposal(spark):
    assert run_checks.run(spark, CHECKS) == 0
    first = spark.table("proposals").count()
    empty = [r.check_id for r in spark.sql("SELECT check_id FROM check_results WHERE row_count = 0").collect()]
    assert empty == []
    assert first > 0
    assert run_checks.run(spark, CHECKS) == 0
    assert spark.table("proposals").count() == first


def test_a_signed_proposal_leaves_the_open_list(spark):
    pid = spark.table("open_proposals").first().proposal_id
    sql = "\n".join(l for l in (ROOT / "sql" / "decide.sql").read_text().splitlines() if not l.startswith("--"))
    sql = re.sub(r"IDENTIFIER\(:catalog \|\| '\.' \|\| :schema \|\| '\.(\w+)'\)", r"\1", sql)
    before = spark.table("open_proposals").count()
    spark.sql(sql.rstrip().rstrip(";"), args={"decision": "approved", "reason": " ", "proposal_id": pid})
    assert spark.table("open_proposals").count() == before  # no reason, no signature
    spark.sql(sql.rstrip().rstrip(";"), args={"decision": "approved", "reason": "Checked", "proposal_id": pid})
    assert spark.table("open_proposals").count() == before - 1


@pytest.mark.parametrize("name", METRICS)
def test_every_measure_and_dimension_works(spark, name):
    body = METRICS[name]
    measures = {m["name"]: m["expr"] for m in body["measures"]}
    picks = ", ".join(f"{expand(e, measures)} AS {n}" for n, e in measures.items())
    assert spark.sql(f"SELECT {picks} FROM {body['source']}").count() == 1
    for d in body["dimensions"]:
        assert spark.sql(f"SELECT {d['expr']} AS d, count(1) FROM {body['source']} GROUP BY {d['expr']}").count() > 0


def _examples():
    for path in SPACES:
        (space,) = yaml.safe_load(path.read_text())["resources"]["genie_spaces"].values()
        for e in space["serialized_space"]["instructions"]["example_question_sqls"]:
            yield pytest.param(e["sql"][0], id=e["question"][0][:40])


@pytest.mark.parametrize("sql", list(_examples()))
def test_genie_example_queries_return_rows(spark, sql):
    name = re.search(r"schema\}\.(\w+)", sql)[1]
    rows = [r.asDict() for r in spark.sql(local_sql(sql, name)).collect()]
    print(json.dumps(rows[:4], default=str))
    assert rows


def test_functions_return_rows(spark):
    if (ROOT / "scripts").exists():
        vin = spark.sql("SELECT vin FROM mfg_torque_logs WHERE status = 'FAIL' LIMIT 1").first().vin
        assert spark.sql(f"SELECT * FROM vehicle_history('{vin}')").count() >= 2
        trace = spark.table("gold_manufacturing_warranty_trace")
        assert trace.count() == trace.select("claim_id").distinct().count() == spark.table("warranty_claims").count()
    else:
        rows = spark.sql("SELECT * FROM grade_bias_by_rock(25D)").collect()
        assert min(rows, key=lambda r: r.variance_pct).rock == "Skarn"
