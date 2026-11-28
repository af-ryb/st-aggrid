# Clear-selection toolbar item — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A built-in native-toolbar item `stClearSelectionToolbarItem` that clears the grid's selection in one click and always reports it to Python as the synthetic event `stSelectionCleared`.

**Architecture:** A pure module decides the button's state and registers the component in `gridOptions.components` (caller wins). A vanilla AG-Grid toolbar component renders the button, calls `api.deselectAll()` (its own `selectionChanged` carries `source="apiSelectAll"` and is dropped by the collector), then calls a per-mount holder in `context` that `AgGridComponent` wires to `collectNow("stSelectionCleared", {source: "uiClearSelection"})` — unconditionally. Python learns the event name (`SYNTHETIC_UPDATE_ON_EVENTS`) and warns when the item is declared without Enterprise.

**Tech Stack:** TypeScript (Vite, AG-Grid 36.1.0 Enterprise), Python ≥ 3.13, pytest + Playwright e2e.

**Spec:** `docs/superpowers/specs/2026-11-28-clear-selection-toolbar-design.md`

## Global Constraints

- Work in worktree `/home/homelab/repo/streamlit-aggrid-clear-selection`, branch `feature/clear-selection-toolbar`.
- `yarn` is not on PATH: `cd st_aggrid/frontend && COREPACK_ENABLE_DOWNLOAD_PROMPT=0 corepack yarn install` (once in the worktree), then `corepack yarn build`. `st_aggrid/frontend/build/` is committed; a rebuild shows a delete + an add.
- Exact names: item `stClearSelectionToolbarItem`; event `stSelectionCleared`; event source `uiClearSelection`; default label `"Clear selection"`; icon `cancel`; context key `stClearSelection`; Python constant `CLEAR_SELECTION_TOOLBAR_ITEM`.
- The event is sent on every click **regardless of `update_on`**; its `source` must not start with `api`.
- Pure modules import nothing at runtime and are checked with `node <path>.check.ts` (Node 22 strips types).
- `call_grid_api`, `show_toolbar` / `GridToolBar.tsx`, `AgGridResult` are not changed.
- E2e reads rows by `row-index`, never by DOM order.
- Version becomes `2.9.0` in both `pyproject.toml` files; no tag in this branch (`scripts/release.sh` after merge).

## Review Focus

1. A row hidden by a column filter stays selected after the clear — expected cleared; e2e `test_clear_reaches_rows_hidden_by_a_filter` (Task 3).
2. `update_on` naming `selectionChanged` doubles the report — expected exactly one rerun per click; e2e `test_one_rerun_per_clear_with_selection_changed_subscribed` (Task 3).
3. Button left enabled after rows are replaced by a rerun that drops the selected rows — expected disabled; e2e `test_button_disables_when_new_rows_drop_the_selection` (Task 3).
4. Item declared as an object (`{"toolbarItem": ..., "alignment": "right"}`) rather than a string — expected same behaviour, and the enterprise-off warning still fires; unit `test_warns_for_an_object_item` (Task 2), e2e grid 1 uses the object form (Task 3).
5. Grid with no `rowSelection` declares the item — expected no button and no error; e2e `test_no_button_without_row_selection` (Task 3).

---

### Task 1: Pure state + registration helper

**Files:**
- Create: `st_aggrid/frontend/src/selection/clearSelection.ts`
- Create: `st_aggrid/frontend/src/selection/__checks__/clearSelection.check.ts`

**Interfaces:**
- Produces:
  ```ts
  export const CLEAR_SELECTION_ITEM = "stClearSelectionToolbarItem"
  export const CLEAR_SELECTION_EVENT = "stSelectionCleared"
  export const CLEAR_SELECTION_SOURCE = "uiClearSelection"
  export const ST_CLEAR_SELECTION = "stClearSelection"   // context key
  export const DEFAULT_CLEAR_LABEL = "Clear selection"
  export type ClearButtonState = "hidden" | "disabled" | "enabled"
  /** hidden when rowSelection is undefined/null/false/""; otherwise enabled iff selectedCount > 0 */
  export function clearButtonState(rowSelection: unknown, selectedCount: number): ClearButtonState
  /** Sets gridOptions.components[CLEAR_SELECTION_ITEM] = component unless the caller supplied one (then logs under debug). Mutates and returns gridOptions. */
  export function registerClearSelectionItem<T extends { components?: Record<string, unknown> }>(gridOptions: T, component: unknown, debug?: boolean): T
  export type ClearSelectionHolder = { onClear: () => void }
  ```

- [ ] **Step 1: Write the check** — `clearSelection.check.ts`, plain `node:assert`, cases:
  - `clearButtonState(undefined, 3) === "hidden"`, same for `null`, `false`, `""`.
  - `clearButtonState("multiple", 0) === "disabled"`, `("single", 1) === "enabled"`.
  - `clearButtonState({ mode: "multiRow" }, 0) === "disabled"`, `({ mode: "multiRow" }, 2) === "enabled"`.
  - `registerClearSelectionItem({}, C).components[CLEAR_SELECTION_ITEM] === C`.
  - caller wins: `{ components: { stClearSelectionToolbarItem: Mine, other: X } }` keeps `Mine` and `other`.
  - other caller components kept: `{ components: { other: X } }` → both `other` and the item present.
- [ ] **Step 2: Run** `node st_aggrid/frontend/src/selection/__checks__/clearSelection.check.ts` — expect failure (module missing).
- [ ] **Step 3: Implement** `clearSelection.ts` (no runtime imports).
- [ ] **Step 4: Run the check** — expect it to print OK / exit 0. Also `cd st_aggrid/frontend && corepack yarn tsc --noEmit` clean.
- [ ] **Step 5: Commit** `Add the clear-selection state and registration helper`.

### Task 2: Python side — event name, constant, enterprise warning

**Files:**
- Create: `st_aggrid/clear_selection.py`
- Modify: `st_aggrid/aggrid.py` (`SYNTHETIC_UPDATE_ON_EVENTS` at line 38; warning next to the `notes` warning ~line 500; docstrings of `update_on` and `toolbar`)
- Modify: `st_aggrid/__init__.py` (export `CLEAR_SELECTION_TOOLBAR_ITEM`)
- Test: `test/unit/test_clear_selection.py`, `test/unit/test_update_on_validation.py`, `test/unit/test_public_exports.py`

**Interfaces:**
- Produces:
  ```python
  CLEAR_SELECTION_TOOLBAR_ITEM: str = "stClearSelectionToolbarItem"
  def declares_clear_selection(toolbar: object) -> bool
      # True when toolbar is a dict whose "items" list holds the string, or a dict item with toolbarItem == the string
  ```
  `SYNTHETIC_UPDATE_ON_EVENTS == frozenset({"stColorScaleChanged", "stSelectionCleared"})`.
- Module imports nothing from `streamlit`.

- [ ] **Step 1: Write failing tests**
  - `test_update_on_validation.py`: the existing parametrisation over `SYNTHETIC_UPDATE_ON_EVENTS` (if any) now covers both; add `test_selection_cleared_is_synthetic` — `"stSelectionCleared" in SYNTHETIC_UPDATE_ON_EVENTS`; `validate_update_on(["stSelectionCleared"])` passes; `validate_update_on([("stSelectionCleared", 200)])` raises `ValueError` mentioning the name.
  - `test_clear_selection.py`: `declares_clear_selection` → `True` for `{"items": ["stClearSelectionToolbarItem"]}` and `{"items": [{"toolbarItem": "stClearSelectionToolbarItem", "alignment": "right"}]}`; `False` for `None`, `{}`, `{"items": ["agFindToolbarItem"]}`, `{"items": "stClearSelectionToolbarItem"}` (not a list).
  - `test_clear_selection.py`, the `AgGrid` warning, via a helper `_warn_if_clear_selection_without_enterprise(toolbar, grid_options, enable_enterprise_modules)` in `aggrid.py` (pure, testable without a runtime):
    - `test_warns_for_the_toolbar_param` — `pytest.warns(UserWarning, match="stClearSelectionToolbarItem")` with `toolbar={"items": [ITEM]}`, enterprise `False`.
    - `test_warns_for_grid_options_toolbar` — same declared in `grid_options={"toolbar": {...}}`.
    - `test_warns_for_an_object_item`.
    - `test_no_warning_with_enterprise` (`True` and `"enterprise+AgCharts"`) and `test_no_warning_without_the_item` — `warnings.catch_warnings(); simplefilter("error")`.
  - `test_public_exports.py`: `st_aggrid.CLEAR_SELECTION_TOOLBAR_ITEM == "stClearSelectionToolbarItem"`.
- [ ] **Step 2: Run** `uv run pytest test/unit -q` — the new tests fail.
- [ ] **Step 3: Implement** the module, the frozenset entry, the helper (warning text: `"stClearSelectionToolbarItem requires enable_enterprise_modules; the native toolbar does not render in community mode."`, `stacklevel=3` so it points at the `AgGrid` caller), the call inside `AgGrid` after the `toolbar` injection, the export, and docstrings: `update_on` — `"stSelectionCleared"` is raised by the clear-selection toolbar item and is sent whether or not listed; `toolbar` — names the built-in item.
- [ ] **Step 4: Run** `uv run pytest test/unit -q` — all pass.
- [ ] **Step 5: Commit** `Name the stSelectionCleared event and warn on a community-mode clear item`.

### Task 3: The toolbar item, wiring, build, e2e

**Files:**
- Create: `st_aggrid/frontend/src/selection/clearSelectionToolbarItem.ts`
- Modify: `st_aggrid/frontend/src/hooks/useAutoCollect.ts` (`SYNTHETIC_EVENTS` add `"stSelectionCleared"`)
- Modify: `st_aggrid/frontend/src/utils/parsers.ts` (`parseGridOptions`: register item; inject holder)
- Modify: `st_aggrid/frontend/src/AgGridComponent.tsx` (holder ref + assignment during render; pass to both `parseGridOptions` calls)
- Rebuild: `st_aggrid/frontend/build/`
- Create: `test/grid_clear_selection.py`, `test/test_grid_clear_selection.py`

**Interfaces:**
- Consumes: Task 1 exports.
- Produces:
  ```ts
  export class ClearSelectionToolbarItem {
    init(params: IToolbarItemParams): void
    getGui(): HTMLElement
    refresh(params: IToolbarItemParams): boolean   // re-reads label/tooltip, returns true
    destroy(): void
  }
  ```
  `parseGridOptions(data, streamlitTheme?, colorScaleRuntime?, rollupHolder?, clearSelectionHolder?: ClearSelectionHolder)`.

- [ ] **Step 1: Write the e2e app** `test/grid_clear_selection.py`, all grids `enable_enterprise_modules=True`, each prints `runs=<n>` (page-wide counter), and per grid `event_<i>=<result.event_name>` and `selected_<i>=<len(selected_rows or [])>`:
  - 0 flat, `rowSelection={"mode": "multiRow"}`, `toolbar={"items": ["stClearSelectionToolbarItem"]}`, `update_on=["filterChanged"]` (does **not** name the event or `selectionChanged`), column `name` with a text filter. A "drop rows" checkbox reruns with a frame lacking the first two rows.
  - 1 grouped by `region`, `groupSelects: "descendants"`, item declared as `{"toolbarItem": ..., "alignment": "right", "toolbarItemParams": {"label": "Reset"}}`, `update_on=["selectionChanged"]`.
  - 2 no `rowSelection`, item declared. A "select rows" checkbox reruns adding `rowSelection={"mode": "multiRow"}` (live `updateGridOptions`).
- [ ] **Step 2: Write the e2e tests** `test/test_grid_clear_selection.py` (button located as `.ag-toolbar .ag-toolbar-button` inside the grid's `st-key-*` container):
  - `test_button_disabled_until_a_row_is_ticked` — disabled; tick row-index 0 → enabled.
  - `test_clear_reports_an_empty_selection_without_update_on` — grid 0: tick two rows (rerun each), click → no `.ag-row-selected`, `event_0=stSelectionCleared`, `selected_0=0`, button disabled.
  - `test_clear_reaches_rows_hidden_by_a_filter` — grid 0: tick a row, filter it out, click clear, remove the filter → row not selected.
  - `test_button_disables_when_new_rows_drop_the_selection` — grid 0: tick row-index 0, toggle "drop rows" → button disabled.
  - `test_one_rerun_per_clear_with_selection_changed_subscribed` — grid 1: tick a group (rerun), read `runs`, click "Reset" → after `SETTLE`, `runs` grew by exactly 1, `event_1=stSelectionCleared`, `selected_1=0`, no `.ag-row-selected`.
  - `test_custom_label_and_alignment` — grid 1 button text `Reset`, inside `.ag-toolbar-right-start ~ *` (right side).
  - `test_no_button_without_row_selection` — grid 2: no visible clear button, no `stException` on the page; toggle "select rows" → button visible and disabled.
- [ ] **Step 3: Run** `uv run pytest test/test_grid_clear_selection.py -q` — fail (item not registered: AG-Grid logs a missing component, no button).
- [ ] **Step 4: Implement**
  - `clearSelectionToolbarItem.ts`: GUI = `div.ag-toolbar-button-wrapper` > `button.ag-toolbar-button[type=button]` holding `<span class="ag-icon ag-icon-cancel" aria-hidden="true">` (the theme's icon font, no AG-Grid internal helper) and a text span with the label; `aria-label`/`title` = `tooltip ?? label`. State from `clearButtonState(api.getGridOption("rowSelection"), api.getSelectedNodes().length)` applied as wrapper `style.display = "none"` / `button.disabled`. Listeners on `selectionChanged`, `modelUpdated`, `gridOptionsChanged`, removed in `destroy` (guard `api.isDestroyed()`). Click: `api.deselectAll()`, then `(params.context?.[ST_CLEAR_SELECTION] as ClearSelectionHolder | undefined)?.onClear()`, then re-apply state.
  - `parsers.ts`: `registerClearSelectionItem(gridOptions, ClearSelectionToolbarItem, debug)` beside `registerRowFill`; when a holder is passed, `gridOptions.context = {...(gridOptions.context ?? {}), [ST_CLEAR_SELECTION]: holder}` (same shape as the rollup holder injection).
  - `AgGridComponent.tsx`: `const clearSelectionHolderRef = useRef<ClearSelectionHolder>({ onClear: () => {} })`; after `collectNow` is defined, assign `clearSelectionHolderRef.current.onClear = () => collectNow(CLEAR_SELECTION_EVENT, { source: CLEAR_SELECTION_SOURCE })` (mutate the field, keep the object — `context` is read at grid creation only); pass the holder to both `parseGridOptions` calls.
  - `useAutoCollect.ts`: add the event to `SYNTHETIC_EVENTS`; update the comment ("owner calls `collectNow` directly").
  - Build: `cd st_aggrid/frontend && corepack yarn build`.
- [ ] **Step 5: Run** `uv run pytest test/test_grid_clear_selection.py test/test_grid_35_3_features.py test/test_grid_footer_unselectable.py test/test_grid_color_scale_picker.py -q` — all pass; then `node st_aggrid/frontend/src/selection/__checks__/clearSelection.check.ts`.
- [ ] **Step 6: Commit** `Add the stClearSelectionToolbarItem native toolbar item` (source, tests and rebuilt `build/`).

### Task 4: Docs and version 2.9.0

**Files:**
- Modify: `README.md` (install pin line 18 → `@v2.9.0`; new "Clear-selection button" subsection after "### Toolbar"; `update_on` list in the Auto-Collect section names `stSelectionCleared`)
- Modify: `CLAUDE.md` (architecture tree: `selection/clearSelection.ts` (pure) and `selection/clearSelectionToolbarItem.ts`; pure-module list adds `selection/clearSelection.ts`; "When updating AG-Grid" gains item 10)
- Modify: `pyproject.toml`, `st_aggrid/pyproject.toml` (`version = "2.9.0"`)

- [ ] **Step 1: README subsection** — declaration (string and object form, `toolbarItemParams.label`), Enterprise only (community → warning, no button), `stSelectionCleared` is sent on every click whether or not `update_on` lists it, `result.event_name` / `result.selected_rows` read the outcome, button disabled with nothing selected and absent without `rowSelection`, `CLEAR_SELECTION_TOOLBAR_ITEM` constant. One short example.
- [ ] **Step 2: CLAUDE.md item 10** — "The clear-selection item rests on: a string `toolbar.items` entry resolved through `gridOptions.components` (enterprise `normaliseItem` → `userCompFactory`); `deselectAll()` with no mode clearing every selected node (filtered-out included) and dispatching `selectionChanged` synchronously with `source="apiSelectAll"`; the native toolbar rendering under `AllEnterpriseModule` although `ToolbarModule` is not in its static `dependsOn`. Guard: `test/test_grid_clear_selection.py`."
- [ ] **Step 3: Versions** — both files `2.9.0`; run `uv run pytest test/unit/test_component_manifest.py -q` — pass.
- [ ] **Step 4: Full suite** — `uv run pytest -q` — all pass (expected around 700 passed, the slow suite deselected).
- [ ] **Step 5: Commit** `Document the clear-selection item, release 2.9.0`.
