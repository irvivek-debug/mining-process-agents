# Architecture: mining process agents on Databricks

Checked on: 27 December 2026 | Default platform: Databricks | Exceptions: none

**What this is.** 40 fixed checks for a mine site that run as a scheduled job, two Genie Agents for questions, and a list of proposals that a named person signs. It is ready to deploy. It has not been deployed yet.

**What this is not.** The 100 agents in the catalogue are a plan. This setup does not run each of them. The catalogue names 25 tables and 16 of them exist here. Missing: `asset_dependencies`, `bid_parts_edge`, `fatigue_logs_node`, `incident_involvements`, `operator_vehicle_assignments`, `operators_node`, `procurement_bids`, `rfp_items`, `simulation_runs`.

## One case, step by step

The case is `agt14-contract-integrity/price_variance`: prices paid above the agreed price.

| Step | Reads | Decides | Approval | Lands in |
|---|---|---|---|---|
| The checks job starts | `method/owners.yaml` | Which checks run | None | Job run |
| SQL finds the facts | contract_transactions, contracts | Overcharge of 100 US dollars or more is flagged by a fixed rule | None | `check_results` |
| A summary is written | The rows found | Fixed text, or a model if you name one | None | `check_results` |
| A proposal opens | The flagged rows | Skipped if the same evidence is already there | None | `proposals` |
| A person decides | `open_proposals` | Approve or reject, with a reason | Contract manager | `decisions`, under their own name |
| The work happens | The decision | Outside this setup | Contract manager | The contract manager asks the supplier for a credit. The credit itself is booked in the finance system, which is not connected. |

## Seven layers

| Layer | What it is here | Owner |
|---|---|---|
| Decision | One proposal, signed or rejected | The role in `method/owners.yaml` |
| Workflow | Setup job and checks job | Data platform lead |
| Workforce | Reliability engineer, maintenance planner, safety manager, resource geologist, metallurgist, mine controller, shift supervisor, warranty manager, contract manager, head of planning | Each department |
| Live state | `proposals` and `decisions` in Delta | Data platform lead |
| Context | Metric views, functions, and a caution on each check | The metric owner in `data-contract.md` |
| Data | 40 tables in Unity Catalog | Data platform lead |
| Systems | None connected yet | To be named |

## Parts

| Part | Its job | Simpler option, and why not | Status on 27 December 2026 | Way out |
|---|---|---|---|---|
| Unity Catalog and Delta tables | Hold the data and who may see it | Files. They have no access rules | Not looked up | Delta is an open format |
| Lakeflow job on serverless compute | Load data, build views, run checks | A notebook run by hand. Nobody would remember | Environment version 6 is the latest | The code is plain Python and SQL |
| Metric views | Define each number once | A view for each report. The definitions drift apart | Docs give no overall status. They ask for runtime 17.3 or above | The same formulas work in plain SQL |
| Genie Agents | Answer questions in plain words, read only | A dashboard. It only answers what someone thought of | Docs give no status | Metric views and dashboards still work |
| `ai_query` with a Unity Catalog model | Word a summary, if you want that | Fixed text, which is the default | Docs give no status. They ask for runtime 15.4 or above | Leave `model` empty |
| Declarative Automation Bundles | Deploy all of it from this folder | Clicking through screens. It cannot be repeated | `genie_spaces` needs CLI 1.3.0 or later | Create the parts by hand |

There is no agent framework here. Each check is one query, a fixed rule and a short text, so a framework would add a part with no job. Lakebase is left out too: a few signatures a day do not need a transactional database. Add it when many people sign at once from an app.

## Controls

- **Fixed SQL.** A model never writes or picks the SQL for a check.
- **Numbers are tested.** If a model's text holds a number that is not in the rows, the text is thrown away and the fixed text is used. This catches a wrong number. It cannot catch a wrong word.
- **The job cannot approve itself.** `sql/grants.sql` gives the job no write access to `decisions`. Use a service principal for the job that does not own the schema, because an owner can write anywhere in it.
- **Signatures rest on trust.** `sql/decide.sql` records the signed-in user, but anyone with write access to `decisions` could add a row by hand. Use an app with its own identity before a signature has to stand up in an audit.
- **Genie reads views only.** It never gets a raw table. No safety check opens a proposal. Safety and shift results go to `check_results` for the safety manager and the shift supervisor to read, and no Genie Agent can see them.
- **Off switch.** The daily trigger is paused until someone turns it on. Pause it to stop every check.
- **Spending.** The default uses no model. With a model, each check makes at most one call per run.

## When it goes wrong

| Failure | The person sees | The system does |
|---|---|---|
| The data is late | `run_at` is new but the facts are old | **Not caught today.** With live data, add a freshness test to `build_model.py` before turning on the trigger |
| A model is confident and wrong | Fixed text instead of the model's | Drops any text with a number that is not in the rows |
| The approver is away | The proposal stays in `open_proposals` | Nothing is sent. Nobody is chased yet |
| A check breaks | Its line says `error` and the job shows as failed | Runs the other checks first, then fails the job |
| The same finding comes back | One open proposal, not two | Skips a proposal with the same evidence. If the numbers change, a new one opens beside the old one |

## Cost and growth

Cost per decision is not measured, because nothing has run on Databricks. The lines on the bill are serverless job time, the SQL warehouse behind Genie, and model tokens if you turn a model on. The warehouse is likely to grow fastest, because it runs whenever people ask questions. Give it a short auto-stop.

The next check reuses the tables, metric views, access rules, sign-off and tests. It brings one SQL file, one entry in a pack and an owner.

## Hard to undo

- **One schema for everything.** The runner-up is a schema for each layer: raw, cleaned and ready to use. Move to that before real data arrives, because names and grants spread quickly.
- **Decisions kept in Delta.** The runner-up is Lakebase. Many people signing at the same moment would change this.
