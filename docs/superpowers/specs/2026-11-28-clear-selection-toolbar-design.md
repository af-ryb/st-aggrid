# Clear-selection toolbar item — design

Date: 2026-11-28. Source: dash-ai design `dash-ai-LAYOUT-CROSS_FILTER_FORK_DESIGN.md`,
decision 4, slice row 2. Released together with slice row 1 (footer rows never
selectable, PR #12) as 2.9.0.

## Intent

A reader who ticked rows in a cross-filtering grid can only untick them one by
one. The consumer (hitapps web_app, marketing grid) wants a single "Clear
selection" button, as on a Data Studio table. The fork ships it as a built-in
item of AG-Grid's native Quick Access Toolbar, declared by name — no JsCode, the
same way `stRatio` and `stColorScale` are declared. A click clears the grid's
selection in the browser and reports it to Python with the fork's own
synthetic event, so the consumer learns the selection is empty in the same
rerun the click causes.

## Goals

- `toolbar={"items": ["stClearSelectionToolbarItem"]}` (or the same inside
  `grid_options["toolbar"]`) renders a "Clear selection" button in the grid's
  toolbar row, styled by the grid theme.
- A click deselects every selected node, including nodes hidden by the grid's
  filter, and group rows under `groupSelects: "descendants"`.
- After the click the component posts exactly one `grid_state` with
  `eventName == "stSelectionCleared"`, `eventData.source == "uiClearSelection"`
  and every collected method read after the deselect (so `getSelectedRows`, if
  collected, is `[]`). This happens **whether or not** `update_on` names the
  event.
- No `grid_state` is posted for AG-Grid's own `selectionChanged` from the
  clear, even when `update_on` contains `selectionChanged`.
- The button is disabled while nothing is selected, and is not rendered when
  the grid has no row selection.
- Grids that do not declare the item behave exactly as before.

## Non-goals

- A Python command to clear the selection (`call_grid_api` /
  `clear_selection`): deferred until a reset starts in Python (dash-ai design,
  non-goals).
- The floating overlay toolbar (`show_toolbar`, `GridToolBar.tsx`): unchanged,
  gets no clear button.
- Community mode: the Quick Access Toolbar is an Enterprise module; without it
  the item does not render (see Python warning below).
- Clearing a failed block's stored selection — that is web_app's (dash-ai
  decision 7).
- Localisation beyond a caller-supplied label.

## Constraints (AG-Grid 36.1, verified in `main.cjs.js`)

- A string item in `toolbar.items` is normalised to
  `{toolbarItem: <string>, key: <string>}` (enterprise `normaliseItem`) and
  resolved through `userCompFactory.getCompDetails`, i.e. through
  `gridOptions.components[<string>]`. So a component registered under
  `components.stClearSelectionToolbarItem` is picked up by name; an object item
  `{"toolbarItem": "stClearSelectionToolbarItem", "alignment": "right",
  "toolbarItemParams": {...}}` works the same way.
- Item params carry `api` and `context` (`_addGridCommonParams`) plus
  `toolbarItemParams`. The optional `refresh(params)` is called when the
  `toolbar` option changes; returning `false` re-creates the item.
- `api.deselectAll()` with no mode deselects every node in `selectedNodes`
  (filtered-out included), then recomputes group selection under
  `groupSelectsDescendants`, and dispatches `selectionChanged` synchronously
  with `source = "apiSelectAll"`. `useAutoCollect` drops any `api*` source, so
  that dispatch never reaches Python — which is what makes the fork's own event
  necessary, and what keeps it to one `grid_state`.
- The native toolbar renders under the `AllEnterpriseModule` the fork
  registers when `enable_enterprise_modules` is on — measured
  (`test_native_toolbar_renders` passes on the current build), although
  `ToolbarModule` does not appear in `AllEnterpriseModule`'s static
  `dependsOn` in `main.cjs.js`. Re-check on every AG-Grid update.

## Design

### Registration (frontend)

`parseGridOptions` registers the item next to the aggregators, colour scales
and row fill — the one site both the mount path and the live-update path go
through:

- `gridOptions.components.stClearSelectionToolbarItem = ClearSelectionToolbarItem`
  unless the caller supplied a component of that name (caller wins, logged
  under `debug` — the `registerAggFunc` rule).
- Registered unconditionally (cheap; only used if a toolbar names it), so a live
  `toolbar` change that adds the item finds it.

### The item (`selection/clearSelectionToolbarItem.ts`)

A vanilla AG-Grid component (`init` / `getGui` / `destroy` / `refresh`):

- Renders one `<button>` with AG-Grid's own toolbar classes
  (`ag-toolbar-button-wrapper` > `ag-toolbar-button`) so it matches the theme,
  an AG-Grid icon (`cancel`), and the label from
  `toolbarItemParams.label` (default `"Clear selection"`); `tooltip` falls back
  to the label. Disabled via the `disabled` attribute (the toolbar CSS already
  styles `.ag-toolbar-button:disabled`).
- Enabled state = `api.getSelectedNodes().length > 0`, re-evaluated on
  `selectionChanged` and `modelUpdated` (rows replaced or regrouped).
- Hidden (`display: none` on its GUI) when `api.getGridOption("rowSelection")`
  is unset; re-evaluated on `modelUpdated`, so a live update that adds
  `rowSelection` shows it. Removing row selection needs a remount (new `key`),
  as for any option the live update does not carry.
- Without row selection `parseGridOptions` also drops the item from
  `toolbar.items` (`withoutClearItemUnlessSelectable`): AG-Grid draws the
  toolbar row for any non-empty `items`, so a toolbar holding only this item
  would otherwise show as an empty strip. Added after the first review, when
  the test app showed the strip.
- Click: `api.deselectAll()`, then the fork's clear callback (below).
- Listeners are removed in `destroy`; `refresh` returns `true` after re-reading
  the label.

The pure part — "should the button be shown / enabled" from a row-selection
option and a selected count — goes in a pure helper with a `__checks__`
script, per the project convention. The DOM part is covered by e2e.

### Reaching the collector

The item is created by AG-Grid, not React, so it reaches `collectNow` through a
per-mount holder injected into `context` on every parse — the `stRollup`
holder pattern (`ST_ROLLUP_INDEX`): `AgGridComponent` owns
`{ onClear: (api) => void }`, assigned during render so the closure always sees
the current collector, and `parseGridOptions` puts it under a fork key
(`ST_CLEAR_SELECTION`) in `context`. The item calls
`context[ST_CLEAR_SELECTION]?.onClear()`; a missing holder (e.g. a grid built
outside the component) is a no-op after the deselect.

`onClear` calls `collectNow("stSelectionCleared", { source: "uiClearSelection" })`
**unconditionally** — not gated on `update_on`, unlike
`stColorScaleChanged`. The source must not start with `api` (the collector's
programmatic filter).

### Python

- `SYNTHETIC_UPDATE_ON_EVENTS` and the TS `SYNTHETIC_EVENTS` gain
  `"stSelectionCleared"`: naming it in `update_on` is accepted and attaches no
  listener; the tuple (debounce) form raises `ValueError`, as for
  `stColorScaleChanged`.
- `AgGrid` warns (`warnings.warn`, like `notes` in community mode) when the
  toolbar — the `toolbar` param or `grid_options["toolbar"]` — names
  `stClearSelectionToolbarItem` while `enable_enterprise_modules` is off: the
  item would silently not render.
- No new `AgGrid` parameter; `AgGridResult` unchanged — the event is read as
  `result.event_name == "stSelectionCleared"`, the selection as
  `result.selected_rows`. A module constant `CLEAR_SELECTION_TOOLBAR_ITEM` is
  exported for callers who prefer it to the string.
- Docstrings of `update_on` and `toolbar` mention the item and the event.

### Docs and release

- README: a "Clear-selection button" subsection under the toolbar / selection
  docs — declaration, the event, "always sent", Enterprise only, label param.
- CLAUDE.md: architecture tree entry for the new file; the AG-Grid update
  checklist gains the internals this rests on (string toolbar item resolved via
  `components`, `deselectAll()`'s default `apiSelectAll` source).
- Version 2.9.0 in both `pyproject.toml` files; the tag is cut by
  `scripts/release.sh` after merge.

## Tests

- `node src/selection/__checks__/clearSelection.check.ts` — the pure
  show/enable helper (no row selection, legacy string modes, object mode,
  zero/non-zero count).
- Unit (`test/unit`): `stSelectionCleared` in `SYNTHETIC_UPDATE_ON_EVENTS`;
  debounce raises; enterprise-off warning fires for both declaration routes and
  not otherwise.
- E2E `test/test_grid_clear_selection.py` with a standalone app:
  - button present in the toolbar row, disabled with nothing ticked, enabled
    after a tick;
  - click clears a flat multi-row selection; Python sees
    `stSelectionCleared`, `selected_rows` empty — with `update_on` **not**
    naming the event;
  - with `update_on=["selectionChanged"]`: one rerun / one `grid_state` for the
    clear, not two;
  - grouped grid, `groupSelects: "descendants"`: a ticked group and a row
    hidden by a column filter are both cleared (verify after removing the
    filter);
  - no row selection → item not rendered; live update adding `rowSelection`
    shows it;
  - caller-supplied component under the same name wins;
  - custom label via `toolbarItemParams`.

## Approaches considered (dash-ai design, decision 4)

- **Native toolbar item, declared by name — chosen.** In the grid's own
  chrome and theme; no JsCode for the consumer; Enterprise only (the consumer's
  grid already is).
- Button in the fork's floating overlay (`show_toolbar`) — floats over the
  header, drags in fullscreen and search the consumer would have to turn off.
- Python command (`call_grid_api`) + `st.button` near the caption — two
  reruns per clear, delivery depends on script order; deferred.

## Calls made in this spec (not discussed with the owner)

- Item name `stClearSelectionToolbarItem`; source `uiClearSelection`; default
  label `"Clear selection"` (the consumer's UI is English), overridable via
  `toolbarItemParams.label`; icon `cancel`.
- Disabled while nothing is selected; not rendered without row selection.
- Enterprise-off declaration → Python warning, not an error.
- `CLEAR_SELECTION_TOOLBAR_ITEM` constant exported.
