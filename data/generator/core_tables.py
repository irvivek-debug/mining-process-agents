"""Made-up core tables for the method queries: work orders, contracts, geology, plant and safety.

`python core_tables.py OUT_DIR` writes one JSON file per table. The same seed gives the same rows.

Patterns are planted so a check has something to find: PUMP-104A costs the most, some covered
repairs were never claimed, some invoices were paid twice, a tight crusher gap lifts recovery,
and the block model reads too high in one rock type.
"""
from __future__ import annotations

import json
import math
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

from haulage import ROUTES

SEED = 20260810
START, DAYS = date(2026, 1, 1), 167
DATA = Path(__file__).resolve().parents[1]


def _read(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def _day(i: float) -> str:
    return (START + timedelta(days=int(i))).isoformat()


def _time(i: float, hour: float) -> str:
    return (datetime(START.year, START.month, START.day) + timedelta(days=int(i), minutes=int(hour * 60))).isoformat() + "Z"


def maintenance(rng) -> dict[str, list[dict]]:
    assets = [a["asset_id"] for a in _read(DATA / "generated" / "assets.jsonl")]
    parts = [p["part_number"] for p in _read(DATA / "generated" / "inventory_levels.jsonl")]
    core = ["PUMP-104A", "CRUSHER-03", "MILL-01", "TRUCK-08", "CONVEYOR-02"]
    orders, logs, edges = [], [], []
    for n in range(1, 501):
        asset = str(rng.choice(core, p=[0.34, 0.2, 0.18, 0.16, 0.12])) if rng.random() < 0.7 else str(rng.choice(assets))
        # The pump wears out over the last three weeks, so its orders cluster there.
        day = rng.integers(DAYS - 21, DAYS) if asset == "PUMP-104A" and rng.random() < 0.45 else rng.integers(0, DAYS)
        status = str(rng.choice(["COMPLETED", "IN_PROGRESS", "OPEN", "CANCELLED"], p=[0.5, 0.2, 0.22, 0.08]))
        priority = str(rng.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"], p=[0.28, 0.27, 0.25, 0.2]))
        cost = float(np.clip(rng.lognormal(8.3, 0.6), 290, 24000)) * (1.5 if asset == "PUMP-104A" else 1.0)
        wo = f"WO-{990000 + n}"
        orders.append(dict(work_order_id=wo, asset_id=asset, created_at=_time(day, rng.uniform(0, 24)), status=status,
                           priority=priority, repair_cost=round(cost, 2), description=f"{priority.title()} priority repair on {asset}"))
        if status == "COMPLETED":
            logs.append(dict(log_entry_id=f"ML-{len(logs) + 1:05d}", work_order_id=wo, asset_id=asset, parts_replaced=str(rng.choice(parts)),
                             actual_duration_hours=round(float(rng.lognormal(1.5, 0.5)), 1), technician_notes="Repair finished and tested."))
        if rng.random() < 0.45:
            part = str(rng.choice(parts[:4])) if rng.random() < 0.5 else str(rng.choice(parts))
            edges.append(dict(edge_id=f"WP-{len(edges) + 1:05d}", work_order_id=wo, part_number=part))
    cover = []
    for i, asset in enumerate(core * 2):
        begin = START + timedelta(days=-300 + 40 * i)
        cover.append(dict(entitlement_id=f"ENT-{i + 1:03d}", asset_id=asset, oem_vendor=f"Equipment Maker {i % 3 + 1}",
                          component=["Bearing", "Liner", "Drive", "Engine", "Belt"][i % 5], coverage_start=begin.isoformat(),
                          coverage_end=(begin + timedelta(days=365)).isoformat(), source_clause="Parts and labour within term"))
    done = {l["work_order_id"] for l in logs}
    claims = []
    for o in orders:
        when = date.fromisoformat(o["created_at"][:10])
        match = [c for c in cover if c["asset_id"] == o["asset_id"] and c["coverage_start"] <= when.isoformat() <= c["coverage_end"]]
        if o["work_order_id"] in done and match and rng.random() < 0.25 and len(claims) < 30:
            claims.append(dict(claim_id=f"WC-{len(claims) + 1:04d}", entitlement_id=match[0]["entitlement_id"], work_order_id=o["work_order_id"],
                               filed_date=(when + timedelta(days=int(rng.integers(5, 60)))).isoformat(),
                               status=str(rng.choice(["PAID", "PENDING", "REJECTED"], p=[0.5, 0.35, 0.15])), amount_claimed=o["repair_cost"]))
    return dict(erp_work_orders=orders, maintenance_logs=logs, work_order_parts_edge=edges, warranty_entitlements=cover, warranty_claims=claims)


def contracts(rng) -> dict[str, list[dict]]:
    """Terms are read from the sample contract files, so the tables and the documents agree."""
    terms = []
    for path in sorted((DATA / "contracts").glob("CTR-*.txt")):
        f = dict(re.findall(r"(?m)^(Supplier|Part|Unit price|Term|Award):\s+(.+)$", path.read_text()))
        begin, end = f["Term"].split(" to ")
        terms.append(dict(contract_id=path.stem, vendor_name=f["Supplier"], part_number=f["Part"], agreed_unit_price=float(f["Unit price"][4:].replace(",", "")),
                          effective_from=begin, effective_to=end, bid_id=f["Award"][4:], rebate_schedule="See clause 4"))
    paid = []
    for n in range(1, 165):
        c = terms[int(rng.integers(len(terms)))]
        span = (date.fromisoformat(c["effective_to"]) - date.fromisoformat(c["effective_from"])).days
        when = date.fromisoformat(c["effective_from"]) + timedelta(days=int(rng.integers(0, min(span, 330) + (20 if rng.random() < 0.1 else 0))))
        price = c["agreed_unit_price"] * (1 + (rng.uniform(0.02, 0.12) if rng.random() < 0.2 else 0))
        paid.append(dict(transaction_id=f"TX-{n:05d}", contract_id=None if rng.random() < 0.06 else c["contract_id"], vendor_name=c["vendor_name"],
                         part_number=c["part_number"], paid_unit_price=round(float(price), 2), transaction_date=when.isoformat()))
    invoices = [dict(invoice_id=f"INV-{n:05d}", vendor_name=terms[int(rng.integers(len(terms)))]["vendor_name"], invoice_number=f"N{70000 + n}",
                     amount=round(float(rng.lognormal(8.5, 0.7)), 2), payment_date=_day(rng.integers(0, DAYS))) for n in range(1, 169)]
    for k in range(7):  # seven are paid again, three of them under a new number
        first = invoices[k * 20]
        again = date.fromisoformat(first["payment_date"]) + timedelta(days=int(rng.integers(0, 4)))
        invoices.append({**first, "invoice_id": f"INV-{169 + k:05d}", "invoice_number": first["invoice_number"] + ("" if k < 4 else "A"), "payment_date": again.isoformat()})
    rebates = []
    for k in range(6):
        due = round(float(rng.uniform(900, 6000)), 2)
        rebates.append(dict(claim_id=f"RB-{k + 1:03d}", contract_id=terms[k]["contract_id"], period="2026-Q1", amount_entitled=due, amount_claimed=due if k % 2 else round(due * 0.4, 2)))
    return dict(contracts=terms, contract_transactions=paid, invoices=invoices, rebate_claims=rebates, contract_clauses=_read(DATA / "contracts" / "_clauses.jsonl"))


def plant(rng) -> dict[str, list[dict]]:
    crusher, recovery = [], []
    for d in range(DAYS):
        gap, feed = rng.uniform(115, 125), rng.uniform(0.8, 1.4)
        rec = float(np.clip(92.2 - 0.35 * (gap - 120) + rng.normal(0, 1.2), 86, 97))
        crusher.append(dict(asset_id="CRUSHER-03", timestamp=_time(d, 0), gap_size_setting_mm=round(float(gap), 1), feed_rate_tph=round(float(rng.normal(1120, 80)), 1),
                            rotational_torque_nm=round(float(rng.normal(4079, 165)), 1), bypass_valve_open=d == 90))
        recovery.append(dict(concentrator_id="CONC-01", timestamp=_time(d, 0), feed_grade_pct=round(float(feed), 3), recovery_rate_pct=round(rec, 2),
                             tailings_grade_pct=round(float(feed * (100 - rec) / 100), 4), concentrate_grade_pct=round(float(rng.uniform(25, 30)), 2)))
    fleet = [dict(vehicle_id=f"HAUL-{n:02d}", model="Haul truck, 240 t" if n <= 10 else "Haul truck, 290 t", payload_capacity_tons=240.0 if n <= 10 else 290.0,
                  current_payload_tons=round(float(rng.uniform(150, 240)), 1), operational_status=str(rng.choice(["RUNNING", "STANDBY", "DOWN"], p=[0.75, 0.15, 0.1])),
                  gps_location="Pit", last_telemetry_sync=_time(DAYS - 1, rng.uniform(0, 24))) for n in range(1, 16)]
    return dict(crusher_states=crusher, metallurgical_recovery=recovery, fleet_vehicles=fleet, haulage_routes=ROUTES)


def geology(rng) -> dict[str, list[dict]]:
    rocks = ["Porphyry", "Skarn", "Oxide", "Breccia"]
    true, blocks = {}, []
    for ix in range(10):
        for iy in range(10):
            for iz in range(10):
                rock = rocks[(ix // 3 + iy // 4) % 4]
                grade = float(np.clip(rng.normal(1.05 - 0.02 * iz, 0.12), 0.2, 2.0))
                true[ix, iy, iz] = grade
                blocks.append(dict(block_id=f"BLOCK-{ix:02d}-{iy:02d}-{iz:02d}", centroid_x=485100.0 + 50 * ix, centroid_y=7432100.0 + 50 * iy, centroid_z=325.0 + 25 * iz,
                                   lithology_type=rock, specific_gravity=round(float(rng.normal(2.7, 0.1)), 2),
                                   copper_grade_pct_est=round(grade * (1.18 if rock == "Skarn" else 1.0), 3), gold_grade_gpt_est=round(grade * 0.2, 3)))
    holes, assays = [], []
    for h in range(1, 31):
        hole = dict(drill_hole_id=f"DH-{h:03d}", collar_easting=round(float(rng.uniform(485100, 485550)), 1), collar_northing=round(float(rng.uniform(7432100, 7432550)), 1),
                    collar_elevation=560.0, azimuth_degrees=round(float(rng.uniform(0, 360)), 1), dip_degrees=round(float(rng.uniform(-90, -75)), 1), total_depth_meters=250.0)
        holes.append(hole)
        for k in range(10):
            mid = 25.0 * k + 12.5
            flat = mid * math.cos(math.radians(hole["dip_degrees"]))
            x = hole["collar_easting"] + flat * math.sin(math.radians(hole["azimuth_degrees"]))
            y = hole["collar_northing"] + flat * math.cos(math.radians(hole["azimuth_degrees"]))
            z = 560.0 - mid * math.sin(math.radians(-hole["dip_degrees"]))
            cell = tuple(int(np.clip(round(v), 0, 9)) for v in ((x - 485100) / 50, (y - 7432100) / 50, (z - 325) / 25))
            grade = float(max(0.05, true[cell] + rng.normal(0, 0.04)))
            assays.append(dict(drill_hole_id=hole["drill_hole_id"], logged_at=_time(rng.integers(0, DAYS), 9), depth_start_meters=25.0 * k, depth_end_meters=25.0 * (k + 1),
                               copper_grade_pct=round(grade, 3), gold_grade_gpt=round(grade * 0.2, 3), geology_code=rocks[(cell[0] // 3 + cell[1] // 4) % 4][:3].upper()))
    return dict(geological_block_models=blocks, drill_holes=holes, drill_assay_logs=assays)


def safety(rng) -> dict[str, list[dict]]:
    fatigue = []
    for d in range(DAYS):
        for op in range(1, 21):
            deficit = float(np.clip(rng.gamma(2.0, 0.7) + (0.6 if d >= DAYS - 14 else 0), 0, 7))
            fatigue.append(dict(operator_id=f"OP-{op:03d}", timestamp=_time(d, rng.uniform(0, 24)), sleep_deficit_hours=round(deficit, 2), heart_rate_bpm=int(rng.normal(74, 8)),
                                microsleep_events_detected=int(rng.poisson(0.02 + 0.08 * (deficit > 3))), fatigue_alert_triggered=bool(deficit > 3.5 and rng.random() < 0.8)))
    places = ["Haul road, main ramp", "Primary crusher", "Workshop", "Pit floor bench 4"]
    incidents = [dict(incident_id=f"INC-{n:04d}", timestamp=_time(rng.integers(0, DAYS), rng.uniform(0, 24)), location_description=str(rng.choice(places, p=[0.45, 0.25, 0.18, 0.12])),
                      severity_level=str(rng.choice(["LOW", "MEDIUM", "HIGH", "CRITICAL"], p=[0.5, 0.3, 0.15, 0.05])), description="Made-up incident for testing",
                      root_cause="Under review", investigation_status=str(rng.choice(["OPEN", "CLOSED"])), gps_location="Pit") for n in range(1, 61)]
    radio = []
    for n in range(1, 574):
        urgent = bool(rng.random() < 0.05)
        radio.append(dict(channel_id=f"CH-{int(rng.integers(1, 5))}", timestamp=_time(rng.integers(0, DAYS), rng.uniform(0, 24)), transcript="Emergency, stop work." if urgent else "Routine position call.",
                          sentiment_score=round(float(rng.normal(-0.6 if urgent else 0.1, 0.15)), 3), emergency_keyword_flag=urgent, audio_path=None))
    return dict(biometric_fatigue_logs=fatigue, safety_incidents=incidents, radio_communications=radio)


def planning(rng) -> dict[str, list[dict]]:
    names = ["contained_metal_price_usd_per_tonne", "diesel_price_usd_per_litre", "power_price_usd_per_mwh", "recovery_pct", "head_grade_pct", "fx_rate", "freight_usd_per_tonne"]
    base = [9000.0, 1.1, 85.0, 92.0, 1.05, 0.66, 48.0]
    versions, assumptions, scenarios = [], [], []
    for v in range(6):
        out = date(2023, 7, 1) + timedelta(days=182 * v)
        review = out + timedelta(days=182)
        versions.append(dict(plan_version_id=f"PV-{v + 1}", published_date=out.isoformat(), next_review_date=review.isoformat()))
        for name, value in zip(names, base):
            stale = review - timedelta(days=int(rng.integers(20, 160)))
            assumptions.append(dict(assumption_id=f"AS-{len(assumptions) + 1:03d}", plan_version_id=f"PV-{v + 1}", metric_name=name, assumed_value=round(value * float(rng.normal(1, 0.05)), 3),
                                    effective_date=out.isoformat(), superseded_date=stale.isoformat() if rng.random() < 0.8 else None))
        for k in range(2):
            scenarios.append(dict(scenario_id=f"SC-{v * 2 + k + 1:02d}", plan_version_id=f"PV-{v + 1}", assumption_delta="Price down 10%" if k else "Recovery down 2 points",
                                  reversal_trigger="Quarterly review", reversal_cost=round(float(rng.lognormal(13.5, 0.5)), 2)))
    price, deck = 8800.0, []
    for m in range(61):
        price = float(np.clip(price * rng.normal(1.002, 0.035), 6500, 12500))
        deck.append(dict(price_date=date(2021 + (5 + m) // 12, (5 + m) % 12 + 1, 1).isoformat(), contained_metal_price_usd_per_tonne=round(price, 1)))
    return dict(plan_versions=versions, plan_assumptions=assumptions, plan_scenarios=scenarios, contained_metal_price_deck=deck)


def build() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for i, make in enumerate((maintenance, contracts, plant, geology, safety, planning)):
        out.update(make(np.random.default_rng([SEED, i])))
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in build().items():
        (folder / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
        print(f"{name}: {len(rows)} rows")
