"""Compute monthly ramped sales capacity for a plan year and the gap to target."""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

from .capacity import Settings, compute, parse_reps, read_csv


def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        if rows:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="salescap", description=__doc__)
    p.add_argument("reps", help="CSV with rep_id, start_month, annual_quota, end_month")
    p.add_argument("--settings", required=True, help="JSON settings file")
    p.add_argument("--out", default="out")
    a = p.parse_args(argv)

    try:
        s = Settings.load(a.settings)
        reps, errors = parse_reps(read_csv(a.reps))
    except (ValueError, TypeError, OSError) as e:
        print(f"ERROR {e}", file=sys.stderr)
        return 1
    for e in errors:
        print(f"ERROR {e}", file=sys.stderr)
    monthly, rep_rows = compute(reps, s)
    total = sum(m["effective_capacity"] for m in monthly)
    gap = s.target - total
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "monthly_capacity.csv", monthly)
    write_csv(out / "rep_capacity.csv", rep_rows)
    lines = [f"# Sales capacity {s.plan_year}", "",
             f"Reps: {len(reps)} ({sum(r['planned_hire'] == 'yes' for r in rep_rows)} planned hires)",
             f"Ramp: {s.ramp_months} months {s.ramp_curve}, attainment {s.attainment_pct:g}%, "
             f"attrition {s.monthly_attrition_pct:g}% per month for "
             f"{'all reps' if s.attrition_applies_to == 'all' else 'planned hires only'}", "",
             f"Effective capacity: {total:,.0f}",
             f"Target: {s.target:,.0f}",
             f"Gap (target minus capacity): {gap:,.0f}",
             f"Coverage: {total / s.target:.1%}" if s.target else "Coverage: no target set", "",
             "| Month | Active | Ramping | Expected headcount | Capacity |", "|---|---|---|---|---|"]
    for m in monthly:
        lines.append(f"| {m['month']} | {m['active_reps']} | {m['ramping_reps']} | "
                     f"{m['expected_headcount']} | {m['effective_capacity']:,} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"capacity {total:,.0f} vs target {s.target:,.0f}, gap {gap:,.0f} -> {out}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
