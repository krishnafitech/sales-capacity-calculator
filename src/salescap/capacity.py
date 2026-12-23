"""Compute effective monthly capacity from a rep roster."""
from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from .months import fmt_month, parse_month

ID_PAT = re.compile(r"^[A-Za-z0-9_-]+$")
ATTRITION_SCOPES = ("all", "planned_hires")


@dataclass
class Settings:
    plan_year: int
    ramp_months: int = 3
    ramp_curve: list[float] = field(default_factory=list)
    attainment_pct: float = 100.0
    monthly_attrition_pct: float = 0.0
    target: float = 0.0
    as_of: str = ""
    attrition_applies_to: str = "all"

    def __post_init__(self) -> None:
        if self.ramp_months < 0:
            raise ValueError("ramp_months must be >= 0")
        if not self.ramp_curve:
            self.ramp_curve = [(m + 1) / (self.ramp_months + 1) for m in range(self.ramp_months)]
        if len(self.ramp_curve) != self.ramp_months:
            raise ValueError("ramp_curve must have one value per ramp month")
        if any(not 0 <= v <= 1 for v in self.ramp_curve):
            raise ValueError("ramp_curve values must be between 0 and 1")
        if not 0 <= self.monthly_attrition_pct < 100:
            raise ValueError("monthly_attrition_pct must be 0 to under 100")
        if self.attrition_applies_to not in ATTRITION_SCOPES:
            raise ValueError(f"attrition_applies_to must be one of {', '.join(ATTRITION_SCOPES)}")
        if not self.as_of:
            self.as_of = fmt_month(parse_month(f"{self.plan_year}-01") - 1)

    @classmethod
    def load(cls, path: str | Path) -> "Settings":
        return cls(**json.loads(Path(path).read_text(encoding="utf-8")))

    def ramp_factor(self, months_in: int) -> float:
        if months_in < 0:
            return 0.0
        return self.ramp_curve[months_in] if months_in < self.ramp_months else 1.0


@dataclass
class Rep:
    rep_id: str
    start: int
    quota: float
    end: int | None


def parse_reps(rows: list[dict]) -> tuple[list[Rep], list[str]]:
    reps: list[Rep] = []
    errors: list[str] = []
    seen: set[str] = set()
    for n, r in enumerate(rows, start=2):
        rid = (r.get("rep_id") or "").strip()
        if not ID_PAT.match(rid):
            errors.append(f"line {n}: rep_id '{rid}' must be an ID such as R001 (letters, digits, - or _), not a name")
            continue
        if rid in seen:
            errors.append(f"line {n}: rep_id {rid} appears more than once")
            continue
        seen.add(rid)
        try:
            start = parse_month(r.get("start_month") or "")
            end_text = (r.get("end_month") or "").strip()
            end = parse_month(end_text) if end_text else None
            quota = float(r.get("annual_quota") or "")
        except ValueError as e:
            errors.append(f"line {n} ({rid}): {e}")
            continue
        if quota < 0:
            errors.append(f"line {n} ({rid}): annual_quota must be >= 0")
            continue
        if end is not None and end < start:
            errors.append(f"line {n} ({rid}): end_month is before start_month")
            continue
        reps.append(Rep(rid, start, quota, end))
    return reps, errors


def compute(reps: list[Rep], s: Settings) -> tuple[list[dict], list[dict]]:
    """Return (monthly rows, per-rep rows) for the plan year."""
    first = parse_month(f"{s.plan_year}-01")
    as_of = parse_month(s.as_of)
    keep = 1 - s.monthly_attrition_pct / 100.0
    attain = s.attainment_pct / 100.0
    monthly = []
    per_rep = {r.rep_id: 0.0 for r in reps}
    for month in range(first, first + 12):
        cap = active = ramping = expected = 0.0
        for r in reps:
            if month < r.start or (r.end is not None and month > r.end):
                continue
            months_in = month - r.start
            if r.start > as_of:
                survival = keep ** months_in
            elif s.attrition_applies_to == "all":
                # A current rep is known to be here in the as_of month. Attrition counts from then.
                survival = keep ** (month - as_of)
            else:
                survival = 1.0
            ramp = s.ramp_factor(months_in)
            value = r.quota / 12.0 * ramp * attain * survival
            cap += value
            per_rep[r.rep_id] += value
            active += 1
            ramping += int(ramp < 1)
            expected += survival
        monthly.append({"month": fmt_month(month), "active_reps": int(active), "ramping_reps": int(ramping),
                        "expected_headcount": round(expected, 2), "effective_capacity": round(cap)})
    rep_rows = [{"rep_id": r.rep_id, "start_month": fmt_month(r.start),
                 "planned_hire": "yes" if r.start > as_of else "no",
                 "plan_year_capacity": round(per_rep[r.rep_id])} for r in reps]
    return monthly, rep_rows


def read_csv(path: str | Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))
