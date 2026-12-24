import csv
from pathlib import Path

import pytest

from salescap.capacity import Rep, Settings, compute, parse_reps
from salescap.cli import main
from salescap.months import fmt_month, parse_month

EX = Path(__file__).resolve().parents[1] / "examples"


def m(t):
    return parse_month(t)


def test_month_roundtrip_and_bad_month():
    assert fmt_month(m("2027-12")) == "2027-12"
    assert m("2027-01") - m("2026-12") == 1
    with pytest.raises(ValueError):
        parse_month("2027-13")


def test_fully_ramped_rep_full_year():
    s = Settings(plan_year=2027, ramp_months=3, attainment_pct=100)
    monthly, reps = compute([Rep("R1", m("2020-01"), 1_200_000, None)], s)
    assert all(x["effective_capacity"] == 100_000 for x in monthly)
    assert reps[0]["plan_year_capacity"] == 1_200_000


def test_default_linear_ramp_and_custom_curve():
    s = Settings(plan_year=2027, ramp_months=3)
    assert s.ramp_curve == [0.25, 0.5, 0.75]
    assert s.ramp_factor(5) == 1.0
    with pytest.raises(ValueError):
        Settings(plan_year=2027, ramp_months=2, ramp_curve=[0.5])


def test_new_hire_ramp_attrition_and_end_month():
    s = Settings(plan_year=2027, ramp_months=2, ramp_curve=[0.5, 0.75], attainment_pct=80,
                 monthly_attrition_pct=10)
    monthly, _ = compute([Rep("H1", m("2027-11"), 1_200_000, None)], s)
    assert monthly[9]["effective_capacity"] == 0
    assert monthly[10]["effective_capacity"] == round(100_000 * 0.5 * 0.8)
    assert monthly[11]["effective_capacity"] == round(100_000 * 0.75 * 0.8 * 0.9)
    monthly, _ = compute([Rep("L1", m("2020-01"), 1_200_000, m("2027-03"))], s)
    assert [x["active_reps"] for x in monthly] == [1, 1, 1] + [0] * 9


def test_current_rep_attrition_counts_from_as_of():
    # Version 0.1.0 gave a current rep no attrition at all, so this returned 1,200,000.
    s = Settings(plan_year=2027, ramp_months=0, monthly_attrition_pct=2)
    monthly, reps = compute([Rep("R1", m("2026-06"), 1_200_000, None)], s)
    expected = [round(100_000 * 0.98 ** k) for k in range(1, 13)]
    assert [x["effective_capacity"] for x in monthly] == expected
    assert monthly[0]["expected_headcount"] == 0.98
    assert reps[0]["plan_year_capacity"] == round(sum(100_000 * 0.98 ** k for k in range(1, 13)))


def test_planned_hires_only_setting_matches_old_behaviour():
    s = Settings(plan_year=2027, ramp_months=0, monthly_attrition_pct=50, attrition_applies_to="planned_hires")
    monthly, _ = compute([Rep("R1", m("2026-06"), 1_200_000, None)], s)
    assert monthly[-1]["effective_capacity"] == 100_000
    with pytest.raises(ValueError):
        Settings(plan_year=2027, attrition_applies_to="nobody")


def test_formula_matches_a_simulation_where_anyone_can_leave():
    import random
    rng = random.Random(11)
    reps = [Rep(f"R{i}", m("2025-01") + i, 1_200_000, None) for i in range(20)] + \
           [Rep(f"H{i}", m("2027-02") + i, 1_200_000, None) for i in range(6)]
    s = Settings(plan_year=2027, ramp_months=3, monthly_attrition_pct=2, attainment_pct=90)
    total = sum(x["effective_capacity"] for x in compute(reps, s)[0])
    as_of, first, paths, got = m(s.as_of), m("2027-01"), 4000, 0.0
    for _ in range(paths):
        for r in reps:
            t0 = r.start if r.start > as_of else as_of
            for month in range(max(first, r.start), first + 12):
                if month > t0 and rng.random() < 0.02:
                    break
                got += r.quota / 12 * s.ramp_factor(month - r.start) * 0.9
    assert abs(got / paths / total - 1) < 0.01


def test_names_duplicates_and_bad_dates_rejected():
    rows = [{"rep_id": "Jane Doe", "start_month": "2025-01", "annual_quota": "1", "end_month": ""},
            {"rep_id": "R1", "start_month": "2025-01", "annual_quota": "1", "end_month": ""},
            {"rep_id": "R1", "start_month": "2025-01", "annual_quota": "1", "end_month": ""},
            {"rep_id": "R2", "start_month": "2025-05", "annual_quota": "1", "end_month": "2025-01"},
            {"rep_id": "R3", "start_month": "May-25", "annual_quota": "1", "end_month": ""}]
    reps, errors = parse_reps(rows)
    assert [r.rep_id for r in reps] == ["R1"]
    assert len(errors) == 4 and "not a name" in errors[0]


def test_example_end_to_end(tmp_path):
    rc = main([str(EX / "reps.csv"), "--settings", str(EX / "settings.json"), "--out", str(tmp_path)])
    assert rc == 0
    monthly = list(csv.DictReader(open(tmp_path / "monthly_capacity.csv")))
    assert len(monthly) == 12 and monthly[0]["month"] == "2027-01"
    text = (tmp_path / "summary.md").read_text()
    assert "Gap (target minus capacity)" in text
