# Changelog

## 0.2.0

- Attrition now applies to current reps too, counted from the `as_of` month. Version 0.1.0 applied it to planned hires only, so current reps never left unless they had an `end_month`. Tested against a simulation in which every rep can leave each month, the old figure was about 12 percent too high at 2 percent monthly attrition with 40 current reps and 12 planned hires.
- New setting `attrition_applies_to`: `all` (default) or `planned_hires` (the 0.1.0 behaviour).
- The summary states which reps attrition applies to.
- New tests: attrition for a current rep, the old-behaviour setting, and the formula against a simulation.

## 0.1.0

- First version.
