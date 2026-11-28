# Footer rows are never selectable — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** No footer row (grand total, group subtotal, pinned or not) can be selected by checkbox, Space or click, in every grid, with no option.

**Architecture:** A pure helper marks every footer node `selectable = false` (and dispatches `selectableChanged` so a rendered checkbox follows). `AgGridComponent` runs it once in `onGridReady` and on every `modelUpdated`. AG-Grid's own `isRowSelectionBlocked(footerNode)` then refuses all user selection paths.

**Tech Stack:** TypeScript/React (Vite), AG-Grid 36.1.0 Enterprise, Playwright e2e via pytest.

**Spec:** `docs/superpowers/specs/2026-11-28-footer-unselectable-design.md`

## Global Constraints

- Work in worktree `/home/homelab/repo/streamlit-aggrid-footer-unselectable`, branch `feature/footer-unselectable`.
- `yarn` is not on PATH: `cd st_aggrid/frontend && COREPACK_ENABLE_DOWNLOAD_PROMPT=0 corepack yarn install` (once in the worktree), then `corepack yarn build`. `st_aggrid/frontend/build/` is committed; a rebuild shows a delete + an add.
- Pure modules import nothing at runtime and are checked with `node <path>.check.ts` (Node 22 strips types).
- No new option, no Python API change, no version bump (2.9.0 ships with slice row 2).
- Caller's `rowSelection.checkboxes`, `suppressKeyboardEvent`, `hideDisabledCheckboxes` are not touched.
- E2e reads rows by `row-index`, never by DOM order.

## Review Focus

1. Grand total with no row grouping (aggregation only): the root is reachable only as a leaf's `parent` — pinned by the check `root footer reached through a leaf`.
2. Regroup / new row data recreates footer nodes: must be unselectable again — e2e `test_regroup_keeps_footers_unselectable`.
3. A checkbox already painted before the flag is set must hide/disable — e2e `test_footer_rows_have_no_checkbox` runs on first render, and the helper dispatches `selectableChanged`.
4. Shift-click range across a subtotal footer must select only leaves, not the group via the footer — e2e `test_shift_range_over_footer_selects_only_leaves`.
5. A grid with footers but no row selection must not throw — grid 3 of the e2e app has no `rowSelection`; `test_grid_without_selection_renders` checks it renders its grand total and the page shows no exception.

---

### Task 1: Pure footer-marking helper

**Files:**
- Create: `st_aggrid/frontend/src/selection/footers.ts`
- Create: `st_aggrid/frontend/src/selection/__checks__/footers.check.ts`

**Interfaces:**
- Produces:
  ```ts
  export type FooterNode = {
    footer?: boolean
    selectable: boolean
    dispatchRowEvent?: (type: "selectableChanged") => void
  }
  export type FooterHost = {
    sibling?: FooterNode | null
    parent?: FooterHost | null
  }
  /** Marks the footer sibling of every node and of its parent unselectable.
   *  Returns how many footers changed. Idempotent. */
  export function markFootersUnselectable(nodes: Iterable<FooterHost>): number
  ```

- [ ] **Step 1: Write the check** — `footers.check.ts`, plain `node:assert`, cases:
  - `group subtotal marked`: host `{sibling: {footer: true, selectable: true}}` → returns 1, `selectable === false`, `dispatchRowEvent` called once with `"selectableChanged"`.
  - `root footer reached through a leaf`: leaf `{parent: root}` where `root.sibling` is a footer → returns 1, root footer unselectable.
  - `non-footer sibling untouched`: `sibling: {footer: false, selectable: true}` stays `true`, returns 0.
  - `idempotent`: second call on the same nodes returns 0 and dispatches nothing more.
  - `shared parent counted once`: two leaves under one root → returns 1.
  - `missing dispatchRowEvent tolerated`: footer without it is still marked.
- [ ] **Step 2: Run** `node st_aggrid/frontend/src/selection/__checks__/footers.check.ts` — expected: fails (module not found).
- [ ] **Step 3: Implement `markFootersUnselectable`** — for each node look at `node.sibling` and `node.parent?.sibling`; write `selectable = false` and dispatch only when it was not already `false` (that is what makes it idempotent and counts the shared root once). No runtime imports. Header comment: why (`isRowSelectionBlocked` checks the footer node itself; `isRowSelectable` never sees footers).
- [ ] **Step 4: Run** the check — expected: exits 0, no output. Also `cd st_aggrid/frontend && corepack yarn tsc --noEmit` — expected: clean.
- [ ] **Step 5: Commit** `git add st_aggrid/frontend/src/selection && git commit -m "Add the footer-marking helper"`

### Task 2: Wire it into the grid, e2e guard, docs, build

**Files:**
- Modify: `st_aggrid/frontend/src/AgGridComponent.tsx` (`onGridReady`, unmount cleanup next to `colorScaleCleanupRef`)
- Create: `test/grid_footer_unselectable.py` (app), `test/test_grid_footer_unselectable.py`
- Modify: `CLAUDE.md` ("When updating AG-Grid", new item 9; architecture tree: `selection/footers.ts`; pure-module list in Conventions), `README.md` ("Read-only grid" or the selection paragraph near `configure_selection`: one line)
- Rebuild: `st_aggrid/frontend/build/*`

**Interfaces:**
- Consumes: `markFootersUnselectable(nodes: Iterable<FooterHost>): number` from Task 1.

- [ ] **Step 1: Write the e2e app** `test/grid_footer_unselectable.py`. Data: `region` (EU×3, US×3), `country` (6 distinct), `bucket` (1/2), `value`. Each grid prints `st.text(f"selected_{i}={len(result.selected_rows or [])}")`, `update_on=["selectionChanged"]`, `key=f"g{i}"`. Common options: `groupDefaultExpanded: -1`, `groupTotalRow: "bottom"`, `suppressRowVirtualisation`, `animateRows: False`, `rowSelection: {"mode": "multiRow", "groupSelects": "descendants", "enableClickSelection": True, "hideDisabledCheckboxes": True, "headerCheckbox": False}`.
  - grid 0: grouped by `region`, `grandTotalRow: "bottom"`; a `st.checkbox("regroup")` switches `rowGroup` from `region` to `bucket` (live `updateGridOptions` path).
  - grid 1: same, `pivotMode: True`, pivot on `bucket`.
  - grid 2: `grandTotalRow: "pinnedBottom"`, `hideDisabledCheckboxes: False`.
  - grid 3: grouped with `grandTotalRow: "bottom"`, no `rowSelection`.
- [ ] **Step 2: Write the tests** (fixtures as in `test/test_grid_row_fill.py`; rows located by auto-group label, addressed by `row-index`; "selects nothing" = no `.ag-row-selected` in the grid and `selected_i=0` after 1.5 s):
  - `test_footer_rows_have_no_checkbox` (grids 0, 1): every `.ag-row-footer` has no visible `.ag-selection-checkbox`; group rows have one.
  - `test_footer_checkbox_disabled_without_hide` (grid 2): a subtotal footer's checkbox input is `disabled`.
  - `test_click_on_footer_selects_nothing` (grids 0, 1, 2 incl. the pinned total): click the grand-total cell, then a subtotal cell.
  - `test_space_on_footer_selects_nothing` (grid 0): focus a footer cell, press Space.
  - `test_group_row_still_selects` (grid 0): tick `EU` → `selected_0=3`.
  - `test_shift_range_over_footer_selects_only_leaves` (grid 0): click leaf `IT`, Shift-click leaf `CA` (an `EU` subtotal lies between) → `selected_0=2`, no group row and no footer `.ag-row-selected`.
  - `test_regroup_keeps_footers_unselectable` (grid 0): tick "regroup", wait for the `bucket` groups, click the grand total → nothing selected.
  - `test_grid_without_selection_renders` (grid 3): grand total row present, no `stException` on the page.
- [ ] **Step 3: Build the current frontend and run** `uv run pytest test/test_grid_footer_unselectable.py -v` — expected: the click/Space/checkbox tests FAIL (footer selects everything); `test_group_row_still_selects` and `test_grid_without_selection_renders` pass.
- [ ] **Step 4: Wire the guard in `onGridReady`** — `const markFooters = () => { if (!event.api.isDestroyed()) markFootersUnselectable(nodesOf(event.api)) }` where `nodesOf` collects `api.forEachNode` nodes into an array (cast to `FooterHost`, one comment that `sibling`/`parent`/`dispatchRowEvent` are AG-Grid internals guarded by this test). Call it once immediately (the first `modelUpdated` may precede `gridReady`), then `addEventListener("modelUpdated", markFooters)`; store the remover in a new `footerGuardCleanupRef` torn down in the existing unmount effect.
- [ ] **Step 5: Rebuild** `cd st_aggrid/frontend && corepack yarn build` and **run** `uv run pytest test/test_grid_footer_unselectable.py -v` — expected: all PASS.
- [ ] **Step 6: Run the neighbours** `uv run pytest test/test_grid_row_fill.py test/test_grid_rollup.py test/test_grid_return.py test/test_grid_cohort_pivot.py -v` and `uv run pytest -m "not e2e"` — expected: all PASS.
- [ ] **Step 7: Docs** — CLAUDE.md item 9: "Footer nodes are outside `childrenAfterGroup`, and the selection block (`isRowSelectionBlocked`) checks the footer node's own `selectable`; the fork marks footers unselectable on `modelUpdated` (guard: `test/test_grid_footer_unselectable.py`)." README: "Footer rows (subtotals and the grand total) are never selectable — their selection would mean 'select the whole group / everything'."
- [ ] **Step 8: Commit** `git add -A st_aggrid/frontend/src st_aggrid/frontend/build test/grid_footer_unselectable.py test/test_grid_footer_unselectable.py CLAUDE.md README.md && git commit -m "Never let a footer row be selected"`
