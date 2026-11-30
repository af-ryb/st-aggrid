# Selection leaf keys over the declared grain — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A selected leaf's group key covers the grouping the colDefs declare, not only what is grouped right now, so a tool-panel regroup never truncates a leaf key into a wider group key.

**Architecture:** The pure walker `selectionGroupKeys` takes a third argument, the grain fields, and appends the ungrouped grain fields to leaf keys; group keys and the collapse rule stay as they are. The `stGetSelectionGroupKeys` collector in `AgGridComponent` reads the grain from the live column defs at every collect.

**Tech Stack:** TypeScript (AG Grid 36.1 enterprise, Vite), Python 3 / Streamlit, Playwright e2e via pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-selection-leaf-grain-keys-design.md`

## Global Constraints

- Release 2.10.1 (patch); both `pyproject.toml` and `st_aggrid/pyproject.toml` carry `version = "2.10.1"`.
- Grain = columns whose colDef has `rowGroup` or `initialRowGroup` truthy, ordered by `rowGroupIndex` / `initialRowGroupIndex`, declaration order otherwise.
- Leaf key field order: current grouping (outermost first), then grain fields not currently grouped (grain order).
- Group keys and the collapse rule are unchanged.
- `null` only when current grouping and grain are both empty, or any current-grouping or grain column has no `field`.
- Not regrouped (current grouping == grain): keys identical to 2.10.0.
- `selection/groupKeys.ts` imports nothing.
- `st_aggrid/frontend/build/` is committed: rebuild after any TypeScript change and commit the bundle.
- Tagging is not part of this plan: `scripts/release.sh 2.10.1 --push` runs from `main` after the PR merges.

## Review Focus

1. **Live columnDefs change** (a consumer's row control changes the grain between reruns): the collector must read the defs at collect time, never memoise them. Task 2 step 3 states it; the reviewer checks that `extraCollectors`' `read` holds no captured grain.
2. **`getColDef()` reflecting state, not declaration** (if AG Grid wrote `rowGroup` back on a tool-panel change, the grain would follow the regroup and the fix would be void): pinned by the e2e in Task 2.
3. **Reader removes every grouping** (flat view of a declared grain): keys must be the selected leaves over the grain, not `null`. Task 1 check.
4. **Grouping by a column outside the grain**: the key carries the extra field (the consumer drops it); it must not lose a grain field. Task 1 check.
5. **Large non-collapsing tree**: appending grain fields must keep the no-spread, dedup-as-you-go walk; the existing 200k-leaf case must still pass. Task 1 step 4.

---

### Task 1: Walker — leaf keys over the grain

**Files:**
- Modify: `st_aggrid/frontend/src/selection/groupKeys.ts`
- Test: `st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts`

**Interfaces:**
- Produces: `selectionGroupKeys(root: KeyTreeNode | null | undefined, fields: ReadonlyArray<string | null | undefined>, grain?: ReadonlyArray<string | null | undefined>): GroupKey[] | null` — `grain` defaults to `[]` (2.10.0 behaviour).

- [ ] **Step 1: Write the failing checks** — append to `groupKeys.check.ts`, using the existing `tree`, `rows`, `ids` helpers (`F = ["region", "country"]`):

```ts
// --- grain: a grain column ungrouped -> leaf keys keep it; group keys do not ---------
{
  const t = tree(rows(), ["region"], { selected: ids(1) })
  assert.deepEqual(selectionGroupKeys(t, ["region"], F), [{ region: "EU", country: "DE" }])
  const whole = tree(rows(), ["region"], { selected: ids(1, 2, 3, 4) })
  assert.deepEqual(selectionGroupKeys(whole, ["region"], F), [{ region: "EU" }])
}
// --- grain: grouping reordered -> current fields first, nothing lost -----------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), ["country", "region"], { selected: ids(3) }), ["country", "region"], F),
  [{ country: "FR", region: "EU" }],
)
// --- grain: every grouping removed -> leaf keys over the grain, not null -------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), [], { selected: ids(1, 9) }), [], F),
  [{ region: "EU", country: "DE" }, { region: null, country: "XX" }],
)
// --- grain: grouped by a column outside it -> the extra field rides along ------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), ["install_date"], { selected: ids(1) }), ["install_date"], F),
  [{ install_date: "2026-01-01", region: "EU", country: "DE" }],
)
// --- grain: a grain column without a field -> null; both empty -> null ---------------
assert.equal(selectionGroupKeys(tree(rows(), ["region"]), ["region"], ["region", undefined]), null)
assert.equal(selectionGroupKeys(tree(rows(), []), [], []), null)
// --- grain == grouping: identical to 2.10.0 ------------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3, 4) }), F, F),
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3, 4) }), F),
)
```

Add `install_date` to the `rows()` fixture rows (`"2026-01-01"` for ids 1, 2, 5, 6, 9, 10; `"2026-01-02"` otherwise) if it is not there; existing cases ignore it. If `tree(rows, [])` cannot build a root with leaf children, extend `tree` so depth 0 == `fields.length` yields the leaves directly (it already does by its `depth === fields.length` branch — verify).

Restate the random invariant: draw `grain = ["a","b","c"].slice(0, 2 + …)` as today, then `current` = a random-order subset of `grain` (possibly empty); build `tree(rs, current, …)`; compare tuples at **grain** granularity (`tuple(r, grain)`) against `selectionGroupKeys(root, current, grain)`. Keep the dedup assertion.

- [ ] **Step 2: Run, expect failure**

Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts`
Expected: `AssertionError` on the first grain case (leaf key lacks `country`).

- [ ] **Step 3: Implement** the `grain` argument in `groupKeys.ts`: rule 0/1 become "any `null`/`undefined` in `fields` or `grain` → `null`; `fields` and `grain` both empty → `null`". Leaf key = `keyOf(node, names.length)` plus every grain field not in `names`, in grain order, raw values via `raw()`. Group keys (`keyOf(leaves[0], depth)`) unchanged. Update the rules comment at the top (rule 3/4: leaf key = current grouping + rest of the grain).

- [ ] **Step 4: Run, expect pass** — the whole file, including the 200k-leaf case.

Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts`
Expected: exits 0, no output.

- [ ] **Step 5: Commit**

```bash
git add st_aggrid/frontend/src/selection/groupKeys.ts st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts
git commit -m "fix(selection): leaf group keys cover the declared grain"
```

### Task 2: Collector reads the grain; e2e on a regrouped grid; release 2.10.1

**Files:**
- Modify: `st_aggrid/frontend/src/AgGridComponent.tsx` (the `stGetSelectionGroupKeys` entry of `extraCollectors`)
- Modify: `test/grid_selection_group_keys.py`, `test/selection_group_keys_fixture.py`, `test/test_grid_selection_group_keys.py`
- Modify: `README.md` (§ Selection group keys), `CLAUDE.md` (upgrade checklist item 11)
- Modify: `pyproject.toml`, `st_aggrid/pyproject.toml` (version), `st_aggrid/frontend/build/` (rebuilt)

**Interfaces:**
- Consumes: `selectionGroupKeys(root, fields, grain)` from Task 1.

- [ ] **Step 1: Write the failing e2e.** In the stand app add grid 5: same colDefs as grid 0 (`region`, `country` with `rowGroup: True, hide: True`, `groupDefaultExpanded: -1`), plus `columns_state=[{"colId": "country", "rowGroup": False}]` with `columns_state_mode="merge"` (if merge does not ungroup, use `"replace"` with the full state — the point is a live grouping of `region` only). Add `5: ["region", "country"]` to `GROUPING`; bump the readiness wait in `go_to_app` to `>= 6` grids. Tests:

```python
REGROUPED_GRID = 5

def test_regrouped_leaf_key_keeps_the_ungrouped_grain_field(page: Page):
    tick_leaf(page, REGROUPED_GRID, 1)
    wait_json(page, "keys_5", [{"region": "EU", "country": "DE"}])

def test_regrouped_whole_group_still_collapses(page: Page):
    tick_group(page, REGROUPED_GRID, "EU")
    wait_json(page, "keys_5", [{"region": "EU"}])
    wait_marker(page, "rows_5", str(leaves_of(region="EU")))
```

- [ ] **Step 2: Run, expect failure**

Run: `uv run pytest test/test_grid_selection_group_keys.py -k regrouped -v`
Expected: first test FAILS with keys `[{"region": "EU"}]`.

- [ ] **Step 3: Implement the collector change.** In `read(api)`: grain = `api.getColumns()` filtered to `getColDef().rowGroup || getColDef().initialRowGroup`, sorted by `rowGroupIndex ?? initialRowGroupIndex`, stable on declaration order, mapped to `getColDef().field`; pass it as the third argument. Compute it inside `read` on every call (no memo — Review Focus 1). Extend the existing debug warning to grain columns without a field. Rebuild: `cd st_aggrid/frontend && COREPACK_ENABLE_DOWNLOAD_PROMPT=0 corepack yarn build`.

- [ ] **Step 4: Run, expect pass** — the whole group-keys e2e file (2.10.0 scenarios must stay green: grids 0–4 are not regrouped).

Run: `uv run pytest test/test_grid_selection_group_keys.py -v`
Expected: all pass (15 tests).

- [ ] **Step 5: Docs and version.** README § Selection group keys: a bullet **Regrouping** — a leaf's key covers the colDefs' declared grouping (`rowGroup` / `initialRowGroup`) even when the reader ungroups or reorders columns in the tool panel; a group key covers the current grouping; grouping by an undeclared column adds that field. Update the `None` bullet: `None` needs neither an active nor a declared grouping. CLAUDE.md item 11: add "`getColDef()` returning the declared `rowGroup` / `initialRowGroup`, not the live grouping". Set `version = "2.10.1"` in both pyproject files.

- [ ] **Step 6: Full verification**

Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts && uv run pytest`
Expected: check exits 0; pytest all pass (2.10.0 baseline: 728 passed, 2 skipped, plus the new tests). `git status` shows the rebuilt `st_aggrid/frontend/build/` changed.

- [ ] **Step 7: Commit**

```bash
git add st_aggrid/frontend/src/AgGridComponent.tsx st_aggrid/frontend/build test/ README.md CLAUDE.md pyproject.toml st_aggrid/pyproject.toml
git commit -m "fix(selection): collect the declared grain for leaf keys, release 2.10.1"
```
