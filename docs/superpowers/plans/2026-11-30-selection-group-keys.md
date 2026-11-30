# Selection Group Keys Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** An opt-in collect method `stGetSelectionGroupKeys` that returns the
grid's selection as a minimal cover of `{field: raw value}` group keys, read in
Python as `AgGridResult.selection_group_keys`; released as 2.10.0.

**Architecture:** A pure, import-free walker (`selection/groupKeys.ts`) over a
structural RowNode shape, checked under plain `node`; one new entry in
`AgGridComponent`'s `extraCollectors`; one property and one constant in
Python; e2e against a Streamlit app with plain and pivot grouping.

**Tech Stack:** TypeScript (Vite, AG-Grid 36.1.0 enterprise), Python ≥ 3.13,
pytest + Playwright.

**Spec:** `docs/superpowers/specs/2026-11-30-selection-group-keys-design.md`
— read its **Rules** (0–9 plus "Visible") before any task; this plan does not
restate them.

## Global Constraints

- Work in worktree `/home/homelab/repo/streamlit-aggrid-group-keys`, branch
  `feature/selection-group-keys`. Never commit to `main`.
- Frontend via corepack only: `cd st_aggrid/frontend && corepack yarn install`
  once (the worktree has no `node_modules`), `corepack yarn build` after any
  `src/` change. Build output `st_aggrid/frontend/build/` is committed
  (delete + add of hashed files is expected).
- Names, verbatim: collect method `stGetSelectionGroupKeys`; result key
  `selectionGroupKeys`; Python property `selection_group_keys`; constant
  `SELECTION_GROUP_KEYS = "stGetSelectionGroupKeys"`.
- Result shape: `null`/`None` without grouping, without a grouping column's
  `colDef.field`, or before the method ever ran; `[]` when nothing visible is
  selected; otherwise a list of plain objects `{field: value}`, `undefined`
  → `null`, tree order, deduplicated.
- Values are `leaf.data[field]` untouched — never `node.key`, formatted
  values, or `keyCreator` output.
- Visible lists: `childrenAfterAggFilter ?? childrenAfterFilter`.
- `selected_rows`, the default `collect` (`["getSelectedRows"]`) and the
  programmatic-source filter in `useAutoCollect` do not change.
- Version `2.10.0` in `pyproject.toml` and `st_aggrid/pyproject.toml`.
- Rows in e2e are addressed by `row-index`, never DOM order.

## Review Focus

1. **Collapsed groups** (`groupDefaultExpanded: 0`, pivot default): leaves are
   never rendered, but keys must still come from the model, not the DOM.
   Owned by Task 3 (scenario with collapsed pivot grid).
2. **Falsy raw values** — `0`, `false`, `""` in a grouping field must stay
   themselves, not become `null` and not count as "missing". Owned by Task 1.
3. **Live regrouping** (reader drags a column out of / reorders the Row Groups
   panel): fields are resolved at read time, keys follow the new order and
   depth. Owned by Task 1 (field order) and Task 2 (fields read from
   `api.getRowGroupColumns()` on every call).
4. **Empty grid with grouping** (zero rows) and a destroyed grid: `[]`
   resp. `null`, never a throw that kills the whole collect. Owned by Task 2.
5. **Single-row selection** (`mode: "singleRow"`): a ticked leaf gives its
   full key; a deepest group with one leaf collapses to the same key once.
   Owned by Task 1.

---

### Task 1: Pure walker `selection/groupKeys.ts`

**Files:**
- Create: `st_aggrid/frontend/src/selection/groupKeys.ts`
- Create: `st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts`

**Interfaces:**
- Produces:
  ```ts
  export type GroupKey = Record<string, unknown>
  export interface KeyTreeNode {
    level: number
    group?: boolean
    footer?: boolean
    rowPinned?: string | null
    data?: Record<string, unknown> | null
    isSelected(): boolean | undefined
    allLeafChildren?: KeyTreeNode[] | null
    childrenAfterFilter?: KeyTreeNode[] | null
    childrenAfterAggFilter?: KeyTreeNode[] | null
  }
  /** `fields`: row-group columns' colDef.field, outermost first; a
   *  `null`/`undefined` entry = a grouping column without a field (rule 0). */
  export function selectionGroupKeys(
    root: KeyTreeNode | null | undefined,
    fields: ReadonlyArray<string | null | undefined>,
  ): GroupKey[] | null
  ```
  A node's grouping depth is `level + 1` for groups (root `level` = -1);
  `key(G)` uses `fields.slice(0, G.level + 1)`, a leaf uses all `fields`.

- [ ] **Step 1: Write the check file** — plain `node:assert/strict`, header
  comment with the run command (as `clearSelection.check.ts`). Build trees
  with a small local helper `tree(rows, fields, {selected, hidden,
  aggHidden})` that groups rows like AG-Grid (sets `level`, `group`,
  `allLeafChildren`, `childrenAfterFilter`, and `childrenAfterAggFilter` only
  when `aggHidden` is given). Fixture rows over fields `["region", "country"]`:
  `EU/DE ×2, EU/FR ×1, US/US ×2, null/null ×1` (one leaf with `region: null`).
  Assertions (each a block with a comment):
  - `selectionGroupKeys(root, [])` → `null`; `(root, ["region", undefined])`
    → `null`; `(null, ["region"])` → `[]`.
  - nothing selected → `[]`.
  - one DE leaf → `[{region:"EU", country:"DE"}]`.
  - both DE leaves → same single key (dedup, rule 6).
  - all EU leaves → `[{region:"EU"}]`.
  - all EU + one US leaf → `[{region:"EU"}, {region:"US", country:"US"}]`
    (tree order).
  - EU all selected but FR leaf hidden by filter → `[{region:"EU",
    country:"DE"}]` (no collapse; hidden leaf absent).
  - EU all selected, FR group hidden only via `childrenAfterAggFilter` →
    `[{region:"EU", country:"DE"}]`.
  - null leaf selected → `[{region:null, country:null}]`, never `""`.
  - falsy values: rows with `region: 0` and `region: false`, `region: ""`
    each fully selected → keys hold `0`, `false`, `""` exactly.
  - non-uniform raw values under one group (helper option to group two
    leaves with `region` `"2026-01-05"` / `"2026-01-06"` under one node,
    as a keyCreator would) → no collapse: two leaf keys.
  - footer / pinned nodes in children lists with `isSelected() === true`
    → ignored.
  - field order: same tree with `fields` reversed by the helper → keys'
    property order follows `fields`.
  - single leaf under a deepest group, selected → one key.
  - **invariant**, randomised (seeded LCG, 200 trees, 2–3 levels, random
    selection/filter/agg-filter): expand keys to the set of full-grain
    tuples of visible leaves they match; equals the set of tuples of
    visible selected leaves (reference walker written in the check file).

- [ ] **Step 2: Run it, expect failure**
  Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts`
  Expected: fails to import `../groupKeys.ts`.

- [ ] **Step 3: Implement `selectionGroupKeys`** in `groupKeys.ts`,
  import-free, file comment citing the spec rules. Approach: one recursive
  pass returning, per node, `{keys, visibleSelected, visibleCount}`; a group
  collapses iff `visibleSelected === visibleCount === allLeafChildren.length`
  and raw-uniform on `key(G)`'s fields (compare with `===` after mapping
  `undefined` → `null`). Read leaf selection only as `isSelected() === true`
  on non-group nodes. Dedup by `JSON.stringify` of the ordered pairs.

- [ ] **Step 4: Run the check, expect `OK`-silent exit 0**
  Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts && echo OK`
  Also: `cd st_aggrid/frontend && corepack yarn install && npx tsc --noEmit`
  → no errors.

- [ ] **Step 5: Commit** — `Add the pure selection group-key walker`.

---

### Task 2: Collector, Python property and constant

**Files:**
- Modify: `st_aggrid/frontend/src/hooks/useAutoCollect.ts` (`ExtraCollectors`, call site)
- Modify: `st_aggrid/frontend/src/AgGridComponent.tsx` (`extraCollectors`)
- Create: `st_aggrid/selection_group_keys.py`
- Modify: `st_aggrid/result.py`, `st_aggrid/__init__.py`
- Test: `test/unit/test_result.py`, `test/unit/test_public_exports.py`
- Rebuild: `st_aggrid/frontend/build/`

**Interfaces:**
- Consumes: `selectionGroupKeys(root, fields)` from Task 1.
- Produces:
  - `ExtraCollectors = Record<string, { key: string; read: (api: GridApi) => unknown }>`;
    `useAutoCollect` calls `extra.read(target)`. `stGetColorScaleState`'s
    `read` ignores the argument.
  - `extraCollectors.stGetSelectionGroupKeys = { key: "selectionGroupKeys", read }`
  - Python: `st_aggrid.SELECTION_GROUP_KEYS: str = "stGetSelectionGroupKeys"`;
    `AgGridResult.selection_group_keys -> Optional[List[Dict[str, Any]]]`.

- [ ] **Step 1: Write failing Python tests**
  - `test_result.py::test_selection_group_keys_reads_the_collected_value`:
    component result with `grid_state={"selectionGroupKeys": [{"region": "EU"}]}`
    → property `== [{"region": "EU"}]`.
  - `::test_selection_group_keys_keeps_empty_list_and_none`: `[]` → `[]`
    (not `None`); key absent → `None`; `grid_state` `None` → `None`.
  - `test_public_exports.py::test_selection_group_keys_constant`:
    `st_aggrid.SELECTION_GROUP_KEYS == "stGetSelectionGroupKeys"` and in
    `__all__`.

- [ ] **Step 2: Run, expect FAIL**
  Run: `uv run pytest test/unit/test_result.py test/unit/test_public_exports.py -q`

- [ ] **Step 3: Implement Python** — `selection_group_keys.py` holds the
  constant with a `#:` comment (pattern: `clear_selection.py`); export it in
  `__init__.py` (import, module docstring line, `__all__`); property in
  `result.py` after `color_scale_state`, docstring: `None` until collected,
  without grouping, or with a field-less grouping column; `[]` nothing
  visible selected; leaves hidden by any grid filter are excluded, unlike
  `selected_rows`; values are raw row values.

- [ ] **Step 4: Run, expect PASS** (same command).

- [ ] **Step 5: Frontend wiring.**
  - `useAutoCollect.ts`: widen `ExtraCollectors.read` to take the api;
    pass `target`.
  - `AgGridComponent.tsx`: add the entry. `read(api)`:
    `api.isDestroyed()` → `null`; `fields = api.getRowGroupColumns().map(c =>
    c.getColDef().field)`; root = climb `.parent` from the first node of
    `api.forEachNode` (none → pass `null`); `return selectionGroupKeys(root,
    fields)`. With `debug` and a field-less grouping column,
    `console.warn` once per call naming the colId. Wrap nothing else —
    `useAutoCollect` already catches per-method errors.
  - Update the `extraCollectors` comment to name both methods.

- [ ] **Step 6: Build**
  Run: `cd st_aggrid/frontend && corepack yarn build`
  Expected: success; exactly one `build/index-*.js` and one `index-*.css`.

- [ ] **Step 7: Run unit suite** — `uv run pytest -m "not e2e" -q` → all pass.

- [ ] **Step 8: Commit** — `Collect selection group keys as stGetSelectionGroupKeys`
  (include the rebuilt `build/`).

---

### Task 3: End-to-end guard

**Files:**
- Create: `test/grid_selection_group_keys.py` (app)
- Create: `test/test_grid_selection_group_keys.py`

**Interfaces:**
- Consumes: `SELECTION_GROUP_KEYS`, `AgGridResult.selection_group_keys`,
  built bundle from Task 2.

App: frame `region, country, install_date, bucket, value` with a
`region = None` row and ISO-string dates, `getRowId` by a unique `id`
column. Every grid: `rowSelection = {"mode": "multiRow", "groupSelects":
"descendants"}`, `collect=["getSelectedRows", SELECTION_GROUP_KEYS]`,
`update_on=["selectionChanged", "filterChanged"]`, key `g<i>`. Each grid
prints `keys_<i>=<json.dumps(result.selection_group_keys)>` and
`rows_<i>=<len(selected_rows or [])>` and
`tuples_<i>=<json.dumps(sorted grouping tuples of selected_rows)>`. The e2e
suites do not reach the grid api from the page, so the invariant is checked
in two halves: exhaustively, with filters and aggregate filters, by Task 1's
randomised check; and end to end against `selected_rows` in the scenarios
**without** a grid filter, where visible = all. In the filter scenarios the
expected keys are stated explicitly from the app's fixed frame.

  0. grouping `region → country`, expanded.
  1. pivot: row groups `region → install_date`, pivot on `bucket`,
     `aggFunc: "sum"` on `value`, **collapsed** (`pivotDefaultExpanded: 0`).
  2. no grouping.
  3. grouping `region`, collect **without** `SELECTION_GROUP_KEYS`.
  4. grouping `region → country` + `CLEAR_SELECTION_TOOLBAR_ITEM`,
     `enable_enterprise_modules=True`.

- [ ] **Step 1: Write the app and the tests** (one test each):
  - `test_whole_top_group_is_one_key` (grid 0): tick EU group →
    `keys_0=[{"region": "EU"}]`, `rows_0` = number of EU leaves.
  - `test_child_group_gives_two_pair_key` (grid 0).
  - `test_partial_group_gives_child_keys` (grid 0).
  - `test_null_group_key_is_null_not_empty_string` (grid 0).
  - `test_column_filter_blocks_collapse` (grid 0): set a `country` filter
    hiding one EU country, tick EU → keys of visible EU countries only.
  - `test_pivot_collapsed_keys_have_no_pivot_field` (grid 1): tick a
    collapsed region → one key, no `bucket` field; tick a date group →
    `install_date` equals the string in `selected_rows`.
  - `test_pivot_value_filter_blocks_collapse` (grid 1): filter on a pivot
    result column hiding one date group, tick its region → no collapse.
  - `test_keys_cover_selected_rows_without_filter` (grids 0 and 1, the
    unfiltered scenarios above): expanding `keys_<i>` over the app frame's
    grouping tuples gives exactly `tuples_<i>`. Write the expansion as a
    test-module helper over the same frame (import the frame from the app
    module, not a copy).
  - `test_no_grouping_is_none` (grid 2): tick a row → `keys_2=null`.
  - `test_not_collected_is_none_and_rows_unchanged` (grid 3).
  - `test_clear_button_gives_empty_list` (grid 4): tick, click clear →
    `keys_4=[]`.

- [ ] **Step 2: Run against Task 2's bundle, expect PASS**
  Run: `uv run pytest test/test_grid_selection_group_keys.py -v`
  If a test fails, fix the code it exercises (Task 1/2 files), rebuild,
  re-run — do not weaken the assertion.

- [ ] **Step 3: Commit** — `Guard selection group keys end to end`.

---

### Task 4: Docs and 2.10.0

**Files:**
- Modify: `README.md` (new `### Selection group keys` after
  "Clear-selection button")
- Modify: `CLAUDE.md` (tree entry for `selection/groupKeys.ts`; pure-module
  list in Conventions; new item 11 in "When updating AG-Grid")
- Modify: `pyproject.toml`, `st_aggrid/pyproject.toml` (`2.10.0`)
- Modify: `uv.lock` if it records the package version (`uv lock`)

- [ ] **Step 1: README** — what a key is, minimal cover with a
  two-level example (`[{"region": "EU"}, {"region": "US", "country": "US"}]`),
  raw values (dates as in `selected_rows`, `None` not `""`), filtered-out
  leaves excluded incl. pivot value filters, `None` vs `[]`, `groupSelects:
  "self"` → always `[]`, usage snippet with `SELECTION_GROUP_KEYS`.
- [ ] **Step 2: CLAUDE.md item 11** — internals relied on:
  `allLeafChildren`, `childrenAfterFilter`, `childrenAfterAggFilter` (set
  only by the aggregate-filter stage), `rowGroupColumn`/`getRowGroupColumns`,
  leaf `isSelected()`; guard `test/test_grid_selection_group_keys.py`.
- [ ] **Step 3: Versions** to `2.10.0`; rebuild not needed unless `src/`
  changed.
- [ ] **Step 4: Full verification**
  Run: `node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts &&
  uv run pytest -q` → all pass (report counts; slow suite excluded by
  default). Also `uv run ruff check st_aggrid test`.
- [ ] **Step 5: Commit** — `Document selection group keys, release 2.10.0`.
  Tagging happens after merge via `scripts/release.sh`, not in this plan.
