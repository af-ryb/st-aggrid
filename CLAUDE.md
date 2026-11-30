# CLAUDE.md — streamlit-aggrid

## Project

Streamlit AG-Grid component v2, built on **Custom Components v2** (CCv2, no iframe).
Originally forked from [PablocFonseca/streamlit-aggrid](https://github.com/PablocFonseca/streamlit-aggrid);
detached from its fork network and renamed to `af-ryb/st-aggrid` (matching the
distribution name) on 2026-10-04, so it is a standalone repo and pull requests
default to it. GitHub redirects the old `af-ryb/streamlit-aggrid` URL — never
create a new repo under that name, or every old pin breaks. The `upstream`
remote still points at the original for manual cherry-picks — there is no
"Sync fork".
Work happens on feature branches merged into `main` by PR; releases are tags on
`main` cut by `scripts/release.sh`.

Read-only grid — no cell editing. Focus: display, selection, filtering, sorting, export.

## Architecture

```
st_aggrid/                   # Python package
├── __init__.py              # Public API exports
├── aggrid.py                # Main AgGrid() function + call_grid_api()
├── component.py             # CCv2 component registration (declares JS/CSS globs, lazy)
├── pyproject.toml           # In-wheel component manifest (asset_dir, name, version)
├── result.py                # AgGridResult wrapper
├── grid_options_builder.py  # GridOptionsBuilder helper
├── shared.py                # JsCode, StAggridTheme, AgGridTheme, walk_grid_options
├── aggrid_utils.py          # Data/gridOptions parsing
├── ratio.py                 # Validation for stRatio/stRatioOfRatios/stWeightedAvg declarations
├── color_scale.py           # Validation for stColorScale declarations
├── rollup.py                # Validation + transport for the stRollup totals table
├── row_fill.py              # Validation for stRowFill group-row rules
├── column_state.py          # ColumnState TypedDict + visibility-delta helpers
├── _coldefs.py              # colDef walk shared by the validators
├── _numbers.py              # strict number predicates shared by the validators
└── frontend/                # TypeScript/React frontend (Vite)
    ├── src/
    │   ├── index.tsx                 # CCv2 entry point
    │   ├── AgGridComponent.tsx       # Main React component
    │   ├── ThemeParser.tsx           # Theme handling
    │   ├── customColumns.tsx         # Custom column renderers
    │   ├── utils.ts                  # Frontend utilities
    │   ├── utils/parsers.ts          # Data parsing
    │   ├── utils/gridUtils.ts        # Grid helpers
    │   ├── aggFuncs/foldSums.ts      # Shared folding core, comparator, registration
    │   ├── aggFuncs/stRatio.ts       # Σnum/Σden aggregator
    │   ├── aggFuncs/stRatioOfRatios.ts # to_ratio/from_ratio aggregator
    │   ├── aggFuncs/stWeightedAvg.ts # Σ(v·w)/Σw aggregator
    │   ├── aggFuncs/rollupKey.ts     # group key as AG-Grid builds it (pure)
    │   ├── aggFuncs/stRollup.ts      # server-total lookup, holder, filter rule
    │   ├── colorScales/normalize.ts   # popStats, min-max / z-score gates
    │   ├── colorScales/schemes.ts     # the three palettes and their alpha ramps
    │   ├── colorScales/population.ts  # level-scoped population + memoised stats
    │   ├── colorScales/overrides.ts   # the reader's layer: sanitise, apply a choice, candidate order (pure)
    │   ├── colorScales/menu.ts        # eligibility, the Colour scale ▸ item, the two menu-hook wrappers
    │   ├── colorScales/rowFill.ts     # stRowFill rules: sanitise + group-row predicate (pure)
    │   ├── selection/footers.ts      # footer rows never selectable: mark + dynamic checkboxes (pure)
    │   ├── selection/groupKeys.ts    # selection as minimal-cover group keys (pure)
    │   ├── selection/clearSelection.ts # clear-selection item: names, button state, registration (pure)
    │   ├── selection/clearSelectionToolbarItem.ts # the native toolbar component
    │   ├── colorScales/index.ts       # declaration resolution (three layers), cellStyle, registration
    │   ├── hooks/useAutoCollect.ts   # Auto-collect hook
    │   ├── hooks/useExplicitApiCall.ts
    │   ├── components/GridToolBar.tsx
    │   ├── components/ErrorBoundary.tsx
    │   └── types/AgGridTypes.ts
    ├── vite.config.ts
    └── package.json
test/                        # test/unit is pure Python; everything else is Playwright e2e
```

## AG-Grid Version

**Current: 36.1.0**

AG-Grid packages in `st_aggrid/frontend/package.json`:
- `ag-grid-community` — `36.1.0`
- `ag-grid-enterprise` — `36.1.0`
- `ag-grid-react` — `36.1.0`
- `ag-charts-enterprise` — `14.1.0`

Note: `ag-grid-enterprise` hard-pins `ag-grid-community` at the exact same version,
and depends on `ag-charts-*` at an exact version too — bump all `ag-grid-*` in
lockstep and keep `ag-charts-enterprise` aligned (36.1 requires `ag-charts` 14.1.x),
or the build hits a duplicate-`ag-charts-types` type mismatch. All four are pinned
exactly: a caret range resolves to the newest minor (`^36.1.0` → 36.2.0), which
installs a second copy next to the one `ag-grid-enterprise` pins. Check
`grep -E '^"ag-' yarn.lock` shows one entry per package after an install.

Do not go below 36.1.0: 36.0.x dispatches `gridColumnsChanged` only when the top
level of the column tree changes, so a value column added to a live pivot grid
gets no cell listeners and its cells stop following moves and resizes
(`test_a_value_column_added_live_*` in `test/test_grid_cohort_pivot.py`).

When updating AG-Grid:
1. Update all `ag-grid-*` packages in `st_aggrid/frontend/package.json`
2. Check if `ag-charts-enterprise` needs a compatible version bump
3. Review AG-Grid changelog for breaking changes (API renames, removed options, theme changes)
4. Rebuild frontend: `cd st_aggrid/frontend && corepack yarn install && corepack yarn build`
   (filenames are content-hashed — a rebuild changes them, so `git status` shows
   a delete + an add for `st_aggrid/frontend/build/*`, not a modify)
5. Run e2e tests: `pytest -m e2e`
6. Update version references in `README.md`
7. `stRollup` relies on AG-Grid internals: `getKeyForNode` stringification,
   `createGroupForEmpty` → `""`, and aggregation running before
   `filter_aggregates`. Re-check them in the new build; the guard is
   `test/test_grid_rollup.py`.
8. Re-check `ColumnState` in `column_state.py` against AG-Grid's `ColumnState`
   interface, and that a group footer node still carries `footer: true` (the
   only thing `stRowFill` tells it from its group by; guard:
   `test/test_grid_row_fill.py`).
9. Footer rows are never selectable, and that rests on internals: footer
   nodes (a group's `sibling`, the root's for the grand total, plus a pinned
   total's `pinnedSibling`) are outside `childrenAfterGroup`, so AG-Grid never
   recomputes their `selectable`; `isRowSelectionBlocked` checks the footer
   node's own `selectable` before redirecting to `primaryRow`; and a checkbox
   reads `selectable` when built only if `rowSelection.checkboxes` (or, in
   the legacy string mode, the colDef's `checkboxSelection`) is a function —
   while `checkboxes` is also read for truthiness, so `false` must stay a
   constant. Guard: `test/test_grid_footer_unselectable.py`.
10. The clear-selection item rests on: a string `toolbar.items` entry resolved
   through `gridOptions.components` (enterprise `normaliseItem` →
   `userCompFactory`); `deselectAll()` with no mode clearing every selected
   node (filtered-out included) and dispatching `selectionChanged`
   synchronously with `source="apiSelectAll"`; the native toolbar rendering
   under `AllEnterpriseModule` although `ToolbarModule` is not in its static
   `dependsOn`. The live show/hide of the button after a `rowSelection` change
   rides the `modelUpdated` the fork raises from its unconditional
   `refreshClientSideRowModel("group")` after `updateGridOptions` — 36.1 has
   no public option-changed event (`gridOptionsChanged` is dispatched only on
   the ag-grid-react prop path); a `toolbar` change destroys and re-creates
   the items (the component's `refresh()` is not called in 36.1). Guard:
   `test/test_grid_clear_selection.py`.
11. The selection group keys (`stGetSelectionGroupKeys`) rest on: a group's
   `allLeafChildren` (every leaf under it, filtered or not); `childrenAfterFilter`
   (column/quick filters) and `childrenAfterAggFilter`, which only the
   aggregate-filter stage sets (pivot value-column filters, `groupAggFiltering`)
   and which leaves `childrenAfterFilter` untouched, so visibility is the latter
   falling back to the former; the root found by climbing `.parent` from the
   first `forEachNode` node; `rowGroupColumn` / `api.getRowGroupColumns()` for
   the grouping fields; `getColDef()` returning the declared grouping, not the live one — read with
   the same rules as `extractRowGroupColumns` (`utils/declaredGrouping.ts`:
   `rowGroup` / `initialRowGroup` / `rowGroupIndex` / `initialRowGroupIndex`); and a leaf's own `isSelected()` (never a group's
   tri-state). Guard: `test/test_grid_selection_group_keys.py`.

## Build & Dev

```bash
# Frontend — `yarn` is NOT on PATH; invoke via corepack (Yarn 4 Berry).
cd st_aggrid/frontend
corepack yarn install
corepack yarn build   # rm -rf build && tsc && vite build → st_aggrid/frontend/build/
corepack yarn dev     # dev server on port 3001

# Full build (frontend + Python wheel)
corepack yarn build   # root package.json — builds all workspaces then uv build

# Tests
pytest -m "not e2e"   # fast: pure-Python unit suite in test/unit (seconds)
pytest                # everything except the slow 1M-row performance suite
pytest -m slow        # the performance suite on its own

# Python env (dev)
uv sync        # creates .venv, installs deps + dev group (editable)
uv run pytest  # run tests inside the uv-managed env
```

Package manager: **Yarn 4.1.0 (Berry)** via **corepack** — bare `yarn` is not on PATH, so run `corepack yarn …` (set `COREPACK_ENABLE_DOWNLOAD_PROMPT=0` to skip the prompt). The pinned release is committed at `.yarn/releases/yarn-4.1.0.cjs`.
Build tool: **Vite** (lib mode, single JS bundle + CSS).
Python build: **hatchling** (via `uv build`).

## Key Design Decisions

- **CCv2 no-iframe**: Component registered lazily via `st.components.v2.component()` in `component.py` (see Packaging & asset delivery). JS and CSS are served from `frontend/build` as static assets, not inlined.
- **CSS minification enabled**: assets are served by path (glob-matched filename), not read into an inline string, so `looks_like_inline_content`'s glob-character heuristic never sees the minified CSS — `cssMinify: false` is no longer needed.
- **Single JS bundle**: `inlineDynamicImports: true` — everything in one file for CCv2.
- **Arrow data transfer**: DataFrames sent as Arrow via CCv2, parsed in `utils/parsers.ts`.
- **Auto-collect pattern**: `collect` param specifies AG-Grid API methods to call after events; results returned via `AgGridResult`.
- **Explicit API calls**: `call_grid_api()` writes to `session_state`, executed on next rerun.
- **Three built-in declarative aggregators**: `stRatio`, `stRatioOfRatios`, `stWeightedAvg` — declared in `colDef.context[name]`, sharing one folding core (`aggFuncs/foldSums.ts`). Python (`ratio.py`) validates every declaration against the DataFrame, never against `columnDefs`. See the README's "Declarative aggregation without JavaScript" section for the arithmetic, the zero rule and each aggregator's fallback behaviour.
- **`stRollup` shows, never computes**: a group row's total comes from
  `AgGrid(rollup={"data", "dimensions", "flags"})` — the whole `GROUP BY CUBE`
  answer, full-grain rows included — keyed by the group's unordered
  `{field: groupKey}` set. The totals travel the leaves' own transport (Arrow,
  or the same `to_json` call when the leaves go JSON) and are parsed by the
  same `parseRows`, so values render identically; the key reproduces AG-Grid
  36.1's `getKeyForNode` (NULL and `""` both group under `""`). No total, or a
  filter that removed a leaf under the group → empty, never a sum. The index
  sits in a per-mount holder injected into `context`; a new table swaps it and
  calls `refreshClientSideRowModel("aggregate")`. See the README's
  "Server-computed totals".
- **Five built-in colour schemes, three modes, two scopes**: `neutral`,
  `positive`, `diverging` (ramps), `rank` (the best value in the population)
  and `fill` (a constant colour) — declared in
  `colDef.context["stColorScale"]` with grid-level defaults in
  `gridOptions["context"]`, merged per key. Ramps run `minmax`, `zscore` or
  `anchor` (a fixed reference, no population); `reverse` flips any direction.
  A population is the same column at the same group level after filter and
  sort (`scope: "level"`), or only the row's siblings under one parent
  (`scope: "parent"`, top-level rows then unpainted) — one statistics pass
  either way (`colorScales/population.ts`). A caller-supplied `cellStyle`
  wins over the built-in, as with the aggregators. See the README's
  "Declarative colour scales without JavaScript".
  With `interactive: true` at grid level the reader picks scheme, mode and
  direction per column from the column menu, the cell menu and the Columns
  panel. The choice is a third layer — a `Map` keyed by the *source* colId,
  held by `AgGridComponent` and injected into the grid `context` on every
  parse — never a `colDef.context` mutation: `updateGridOptions` replaces
  colDefs, and a pivot result column's `context` is a copy. It leaves through
  the fork-owned collect method `stGetColorScaleState` and the synthetic
  `update_on` event `stColorScaleChanged` (no listener — the menu calls
  `collectNow`), and returns through the mount-only `color_scale_state` prop.
  `interactive` can be switched on a live grid, in both directions, with no
  remount: `@initial` on `getColumnMenuItems` is typings-only (the key is not
  in the runtime's `INITIAL_GRID_OPTION_KEYS`), so `updateGridOptions` installs
  the hook and the resolver reads it on every open.

- **`stRowFill` fills a group row, not a column**: grid-level rules in
  `gridOptions["context"]["stRowFill"]`, `[{"key", "color"}]`, matching
  `node.group && !node.footer && node.key === key` (subtotal footers, the
  grand total and leaves never). Installed as the built-in `getRowStyle`; a
  caller's `getRowStyle` alongside non-empty rules raises in Python and is
  kept, with a warning, in the frontend. Live changes ride the existing
  `redrawRows()` after `updateGridOptions`.
- **`ColumnState` is a `TypedDict`** with `colId` required (Python ≥ 3.13,
  `typing.Required`), used by `columns_state`, `AgGridResult.column_state`
  and the visibility helpers — the consumer's `ty` gate reads these types.

## Packaging & asset delivery

- Distribution name is **`st-aggrid`**; the importable package is `st_aggrid`.
  These must stay aligned: Streamlit's Components v2 manifest scanner derives
  the package name from the distribution name, so renaming either one alone
  breaks asset discovery.
- The distribution was renamed `streamlit-aggrid` → `st-aggrid` in 2.2.0. `pip
  install` does not uninstall the old distribution, and its dist-info RECORD
  still claims `st_aggrid/*` — running `pip uninstall streamlit-aggrid` after
  installing `st-aggrid` deletes files the new install owns. Existing users
  must `pip uninstall -y streamlit-aggrid` *before* upgrading (see README).
- `st_aggrid/pyproject.toml` is the in-wheel component manifest
  (`asset_dir = "frontend/build"`). Its `version` must match the root
  `pyproject.toml` on every version bump.
- The bundle is served as a static asset, not inlined. Filenames are
  content-hashed (`index-<hash>.js` / `index-<hash>.css`) and each glob in
  `component.py` must match exactly one file — which is why `yarn build`
  wipes `build/` first.
- Component registration is lazy (`get_aggrid_component()`): manifests only
  exist once a Streamlit Runtime is up, so eager registration would break
  plain-Python imports.
- `st_aggrid/frontend/build/` is committed to git on purpose — the project is
  installed straight from git and nothing builds the frontend at install time.
  `.gitattributes` marks it `linguist-generated` and `-diff`, so pull requests
  collapse it and `git diff` prints "Binary files differ" for it.

## Conventions

- Python: no formatter enforced; `ruff check st_aggrid test` must be clean —
  `scripts/release.sh` refuses to tag otherwise (there is no pre-commit hook or CI).
- TypeScript: standard React patterns, functional components with hooks.
- Commits: imperative mood, descriptive of what changed.
- Tests: `test/unit/` is pure Python (no browser, no Streamlit runtime).
  Everything else is Playwright e2e — a `test_*.py` driving a standalone
  Streamlit app of the same name — and is auto-marked `e2e` by
  `test/conftest.py`.
- Ratio tests never hand-type an expected number: `test/ratio_fixture.py` owns
  the data and the arithmetic, and declares the nodes it cannot discriminate.
- The pure modules (`colorScales/normalize.ts`, `schemes.ts`,
  `overrides.ts`, `rowFill.ts`, `aggFuncs/rollupKey.ts`, `selection/footers.ts`,
  `selection/clearSelection.ts`, `selection/groupKeys.ts`) import nothing and are exercised by
  `src/*/__checks__/*.check.ts`, run with plain
  `node <path>.check.ts` — Node 22 strips the types, so the arithmetic has a
  fast test cycle without a JS test runner in a package that ships to the
  browser. `tsconfig.json` sets `allowImportingTsExtensions` for those checks'
  `.ts` import specifiers.