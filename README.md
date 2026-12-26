# sales-capacity-calculator

Computes how much quota a sales team can carry in each month of a plan year, after ramp time, expected attainment and attrition of new hires, and compares the total with a target.

It reads a rep roster CSV you prepare and a small JSON settings file. Reps are identified by ID only. It does not connect to any system. Standard library only.

## What it computes

For each rep and each month of the plan year:

- Ramp factor: months since start index into the ramp curve. After the ramp the factor is 1.0. With no curve given, the ramp is linear (for 3 months: 0.25, 0.5, 0.75).
- Capacity = annual quota / 12 x ramp factor x expected attainment x survival.
- Survival is the chance the rep is still here. For a planned hire (a rep who starts after the `as_of` month, which defaults to the month before the plan year) it is (1 - monthly attrition) raised to the months since start. For a current rep it is (1 - monthly attrition) raised to the months since `as_of`, because the roster only says who is here in that month. A current rep with an `end_month` also stops after that month.
- Set `attrition_applies_to` to `planned_hires` to apply attrition to planned hires only, as version 0.1.0 did. With 40 current reps and 2 percent monthly attrition that setting reports about 12 percent more capacity than a simulation in which anyone can leave.

Then per month: active reps, reps still ramping, expected headcount and effective capacity. Then the year total, the target, the gap (target minus capacity) and coverage.

## Install

```
pip install -e .
```

## Use

```
salescap examples/reps.csv --settings examples/settings.json --out out
```

Writes `out/monthly_capacity.csv`, `out/rep_capacity.csv` and `out/summary.md`. Exits with code 1 if any row has an error.

## Input files

Reps CSV columns: `rep_id, start_month, annual_quota, end_month`

- Months are `YYYY-MM`. `end_month` is optional.
- `rep_id` must be an ID such as R001. Values with spaces are rejected, so names do not end up in the files.

Settings JSON keys: `plan_year`, `ramp_months`, `ramp_curve` (optional, one value per ramp month, 0 to 1), `attainment_pct`, `monthly_attrition_pct`, `target`, `as_of` (optional, `YYYY-MM`), `attrition_applies_to` (optional, `all` or `planned_hires`, default `all`).

The files in `examples/` are invented sample data.

## Tests

```
pip install pytest
pytest -q
```

## Limits

- One attainment percent and one ramp curve for everyone. Segments or roles with different ramps need separate runs.
- Attrition is an expected value, so headcount can be fractional. It is not a forecast of who leaves.
- Backfills for leavers are not added. Put them in the roster as planned hires.
- Capacity is quota-based. It does not model pipeline or seasonality.

## License

Copyright (c) 2026 krishnafitech. All rights reserved.

You may read this code and run it for your own learning and evaluation. You may not redistribute it, sell it or reuse it in other software without written permission. See [LICENSE](LICENSE).
