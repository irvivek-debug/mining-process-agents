"""Read the check packs, run each check's fixed SQL, and prepare what a person signs.

A model may write the short summary. It never picks the SQL, never sees a write tool, and
its text is thrown away if it holds a number that is not in the query result.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
OPS = {">": lambda a, b: a > b, ">=": lambda a, b: a >= b, "<": lambda a, b: a < b, "<=": lambda a, b: a <= b, "==": lambda a, b: a == b}


@dataclass(frozen=True)
class Check:
    check_id: str
    area: str
    owner_role: str
    question: str
    sql: str
    params: dict[str, Any] = field(default_factory=dict)
    guard: str = ""
    flag: dict[str, Any] | None = None
    action: str = ""


def load_checks(root: Path) -> list[Check]:
    """`method/owners.yaml` says who owns each pack, and which results need a decision."""
    owners = yaml.safe_load((root / "method" / "owners.yaml").read_text())
    out = []
    for name, owner in owners.items():
        pack = yaml.safe_load((root / "method" / f"{name}.yaml").read_text())
        decisions = owner.get("decisions") or {}
        for driver in pack["drivers"]:
            if not driver.get("sql"):
                continue
            decision = decisions.get(driver["id"], {})
            if decision and (not decision.get("action") or not decision.get("flag")):
                raise ValueError(f"{name}/{driver['id']}: a decision needs a flag and an action")
            out.append(Check(
                check_id=f"{name}/{driver['id']}", area=owner["area"], owner_role=owner["role"],
                question=driver["question"], sql=(root / "method" / driver["sql"]).read_text(),
                params=driver.get("params") or {}, guard=(driver.get("guard") or "").strip(),
                flag=decision.get("flag"), action=decision.get("action", "")))
    return out


def flagged(rows: list[dict], flag: dict | None) -> list[dict]:
    """The rows that need a decision. A missing value never passes a test by accident."""
    if not flag:
        return []
    test = OPS[flag["op"]]
    return [r for r in rows if r.get(flag["column"]) is not None and test(r[flag["column"]], flag["value"])]


def plain_summary(check: Check, rows: list[dict], hits: list[dict]) -> str:
    if not rows:
        return "The query returned no rows. That is a gap in the data, not a zero."
    if check.flag:
        rule = f"{check.flag['column']} {check.flag['op']} {check.flag['value']}"
        return f"{len(hits)} of {len(rows)} rows meet the rule {rule}."
    return f"{len(rows)} rows returned. No decision is attached to this check."


def _numbers(text: str) -> set[float]:
    return {float(n.replace(",", "")) for n in NUMBER.findall(text)}


def numbers_are_backed(text: str, rows: list[dict], params: dict) -> bool:
    """Every number in the text must appear in the rows, the row count or the settings."""
    allowed = _numbers(json.dumps([rows, params], default=str)) | {float(len(rows))}
    return all(any(abs(n - a) < 1e-9 for a in allowed) for n in _numbers(text))


def prompt(check: Check, rows: list[dict]) -> str:
    return (
        f"You write for the {check.owner_role}. Answer the question in at most two plain sentences, "
        "using only the rows below. Copy numbers exactly. Do not calculate, guess a cause or recommend anything.\n"
        f"Question: {check.question}\nCaution: {check.guard}\nRows: {json.dumps(rows[:30], default=str)}"
    )


def choose_summary(check: Check, rows: list[dict], hits: list[dict], model_text: str | None) -> tuple[str, str]:
    if model_text and rows and numbers_are_backed(model_text, rows[:30], check.params):
        return model_text.strip(), "model"
    return plain_summary(check, rows, hits), "fixed text"
