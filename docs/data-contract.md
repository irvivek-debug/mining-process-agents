# Data contract: mining process agents

Data as of: whenever the setup job last ran | Oldest input allowed: not set, because the data is a sample | Invented data: yes, see Sources

These are the main metrics. The full list and the exact formulas are in `sql/metric_views.yaml`. Owners are proposed roles and still need a yes from each department.

## metric: repair_cost_usd

- **Formula:** Sum of repair cost
- **Counts:** Every work order, by the day it was created
- **Leaves out:** Nothing
- **Owner:** Reliability engineer
- **Trap:** Cancelled orders are in here. Filter on status to leave them out.

## metric: backlog

- **Formula:** Orders that are open or in progress
- **Counts:** Work orders
- **Leaves out:** Completed and cancelled ones
- **Owner:** Maintenance planner
- **Trap:** It counts orders, not hours of work.

## metric: tonnes_total

- **Formula:** Mean payload × trips, added up
- **Counts:** Truck trips by route and half day
- **Leaves out:** Trips on routes that are not listed
- **Owner:** Mine controller
- **Trap:** It is worked out from averages, not from a weighbridge.

## metric: queue_mins_per_trip

- **Formula:** Queue minutes ÷ trips
- **Counts:** Truck trips
- **Leaves out:** Nothing
- **Owner:** Mine controller
- **Trap:** Do not average it again across routes. Add up minutes and trips first.

## metric: mean_recovery_pct

- **Formula:** Average of daily recovery
- **Counts:** Days with crusher and plant readings
- **Leaves out:** Days with only one of them
- **Owner:** Metallurgist
- **Trap:** Every day counts the same, whatever its tonnage.

## metric: overpaid_per_unit_usd

- **Formula:** Sum of paid price minus agreed price, where paid is higher
- **Counts:** Purchases under a contract
- **Leaves out:** Purchases with no contract
- **Owner:** Contract manager
- **Trap:** There is no quantity in the data, so the real figure is higher whenever more than one unit was bought.

## Sources

| Source | Where it comes from | Whose | Grade |
|---|---|---|---|
| Work orders, contracts, geology, plant, safety, plans | Simulator `data/generator/core_tables.py` | Made up | Ready |
| Equipment readings and haulage | `telemetry.py` and `haulage.py` | Made up | Ready |
| Stockpiles, rail, port, tailings, water | `data/generated/` | Made up | Ready, but no check uses them yet |
| Contract wording | `data/contracts/` | Made up | Ready |
| Purchase quantity | None | Not in the data | Missing |
| Site procedures | `method/sop/` | Written for this example | Partial: a real site must replace them |

Promised freshness and measured lag: not measured. No live system is connected.

## Keys

`sql/data_rules.yaml` lists every key that must match and every table that must have rows. The setup job stops if one fails, because a join on keys that do not match returns nothing and raises no error.

## When the data is bad

| Problem | How we notice | What happens |
|---|---|---|
| A table is empty | Setup job test | Stop |
| A key has no partner | Setup job test | Stop |
| A check finds no rows | Row count is zero | Shown as a gap in the data, never as zero |
| A value is missing | The rule skips it | It is not flagged, and it stays visible in the facts |
| Data is late | Not noticed today | See the first failure in `architecture.md` |

## People in the data

`biometric_fatigue_logs` holds made-up health data about operators and `radio_communications` holds made-up speech. With real data, take operator names off on arrival, name who holds the key, and ask the works council first where the law needs it. No Genie Agent can see either table.

## Gaps

| Gap | Owner | Next step |
|---|---|---|
| Purchase quantity is missing, so overpayment is per unit | Contract manager | Add quantity to `contract_transactions` |
| Nine tables named in the catalogue do not exist | Whoever builds those agents | Create them or change the agents |
| Most checks show a finding but no decision rule | Each role in `method/owners.yaml` | Agree a limit and an action, then add both there |
