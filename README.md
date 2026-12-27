# Mining process agents

A Databricks setup for a mine site: 40 fixed checks, two Genie Agents (maintenance and contracts, production and geology), and proposals that a person signs. It comes with a simulator for the data and a catalogue of 100 planned agents.

## What is here

| Folder | What it holds |
|---|---|
| `databricks.yml`, `resources/` | The setup job and the checks job |
| `genie/` | The two Genie Agents, deployed after the setup job |
| `src/`, `sql/` | Loading, metric views, functions, tests on the data, sign-off and access |
| `docs/architecture.md`, `docs/data-contract.md` | How it fits together, and what each number means |
| `mining_agents/catalog/` | 100 agent definitions with process codes, people served, tools and tables |
| `method/` | Step-by-step methods for ten roles and agents, with SQL and site standards |
| `mining_agents/tools/`, `mining_agents/safety/` | Fixed formulas, and filters for health data and untrusted text |
| `docs/` | Product requirements, user profiles, value tree, benchmarks and design language |
| `apps/case/` | A static website that makes the case for change |
| `data/generated/`, `data/contracts/` | Sample data |
| `data/generator/` | Simulators for the core tables, equipment readings and haulage |

## Deploy it

You need the Databricks CLI signed in to your workspace, a Unity Catalog catalog you may create a schema in, and a SQL warehouse. Create the schema `mining_data` in that catalog first. Put your own profile, catalog and warehouse in place of the capitals.

```bash
databricks bundle deploy --profile PROFILE --var catalog=CATALOG
databricks bundle run setup --profile PROFILE --var catalog=CATALOG
databricks bundle run checks --profile PROFILE --var catalog=CATALOG
cd genie && databricks bundle deploy --profile PROFILE --var catalog=CATALOG,warehouse_id=WAREHOUSE_ID
```

Then read `check_results` and `open_proposals`, sign with `sql/decide.sql`, and set access with `sql/grants.sql`. To have a model word the summaries, add `--var model=system.ai.gpt-oss-20b` when you deploy.

**Not tried on a workspace yet.** The loading, the views and all 40 checks were run on open source Spark 4.0. Metric views, Genie Agents, `ai_query` and the deployment itself only exist on Databricks, so expect to fix small things on the first run.

## Try it without Databricks

Open `apps/case/index.html` in a browser. To run the simulators and tests, use Python 3.10 or later:

```bash
pip install -r requirements.txt
PYTHONPATH=.:data/generator python3 -m pytest data/generator/tests
PYTHONPATH=. python3 -m pytest tests
```

The SQL in `method/` is written for Databricks. Install `pyspark` and Java 17 or 21 as well to run the full setup test in `tests/test_databricks_setup.py`.

## About the data

The company, people, contracts and readings are made up. Value ranges in `docs/external-benchmarks.yaml` come from the published sources listed there.

Process codes follow the APQC Process Classification Framework, version 7.2.2. Get the framework itself from APQC.

## Licence

Apache License 2.0, see `LICENSE`. It does not cover Cytoscape.js in `apps/shared/vendor/`, which has its own MIT licence there, the published figures in `docs/external-benchmarks.yaml`, or the APQC process codes and names, which belong to APQC.
