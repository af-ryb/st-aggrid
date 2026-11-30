# Task 3 report: end-to-end guard for selection group keys

Status: DONE. No src/ change, no rebuild.

Files: test/selection_group_keys_fixture.py (frame + coverage maths, no Streamlit),
test/grid_selection_group_keys.py (app, 5 grids), test/test_grid_selection_group_keys.py (13 tests).

Frame: 10 rows, every group has two leaves; region NULL for ids 9, 10 (displays "(Blanks)");
value 1 only for id 3 (bucket A, EU / 2026-01-02), so a pivot filter A > 50 hides exactly that leaf group.

Tests: 13 passed, run 3 times (25 s each), no flakiness. ruff clean.
- grid 0: whole top group, child group (two-pair key), partial (DE whole + one FR leaf), NULL group
  (leaf -> {region: null, country: XX}, then both leaves -> {region: null}), column filter (bucket = A)
  blocks collapse (rows_0=4, keys = DE and FR pair keys).
- grid 1 (pivot, collapsed): region key has no bucket field; date group key equals selected_rows string;
  pivot value filter (A > 50) blocks collapse and the hidden group's leaves are absent.
- invariant (keys expanded over the fixture == tuples of selected_rows) on grids 0 and 1, no grid filter.
- grid 2 -> null; grid 3 (not collected) -> null with rows unchanged; grid 4 clear button -> [].

Both AG-Grid facts hold: pivot leaf groups keep leaf rows, and a pivot-result filter hides groups
through childrenAfterAggFilter.

Self-review / concerns: the invariant is checked end to end only without a grid filter, as briefed;
filtered scenarios state keys explicitly. Fixed an app bug on the way (selected_rows is a DataFrame).
