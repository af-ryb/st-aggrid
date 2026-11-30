# Selection leaf keys over the declared grain — design

Date: 2026-11-30. Source: dash-ai design `dash-ai-LAYOUT-CROSS_FILTER_FORK_DESIGN.md`,
decision 3 (amended 2026-11-30), slice row 1 (cut of 2026-11-30). Release:
2.10.1 (patch: fixes the leaf keys of 2.10.0).

## Intent

2.10.0 builds a leaf's key over the **current** row grouping only. When the
reader removes a grouping column in the tool panel, a ticked leaf loses that
field: ticking one campaign under `fb` with `campaign` ungrouped yields
`{media_source: "fb"}`, and a cross-filtering consumer narrows its neighbours
by every campaign of `fb`. The consumer cannot tell such a truncated leaf key
from an honestly collapsed group key — both look the same.

The fix: a leaf's key covers the whole **grain** — the grouping the colDefs
declare — not just what is grouped right now.

## Goals

- The grain is the colDefs' declared row grouping: columns whose colDef has
  `rowGroup` or `initialRowGroup` truthy, ordered by `rowGroupIndex` /
  `initialRowGroupIndex` (declaration order otherwise). The hitapps consumer
  derives its grain the same way (`row_group_col_ids`).
- A selected visible leaf emits `{field: raw value}` over the current grouping
  (outermost first) followed by the grain columns not currently grouped
  (grain order). Values are `leaf.data[field]`, `undefined` → `null`, as in
  2.10.0.
- Group keys and the collapse rule are unchanged: a group key covers the
  current grouping down to the group's level — "the whole group".
- `null` (not applicable) only when neither a current nor a declared grouping
  exists, or when any current-grouping or grain column has no `field`.
- Current grouping empty, grain declared (the reader removed every group):
  the keys are the selected visible leaves over the grain — not `null`.
- Grid not regrouped (current grouping == grain): keys identical to 2.10.0.

## Non-goals

- Consumer-declared key fields (`selection_key_fields`): rejected — every grid
  with a tool panel would have to know about it, and without it keys lie
  silently.
- Dropping fields outside the grain. A reader who groups by a column outside
  the grain gets keys that carry that field; the consumer drops such keys
  (cutting the field could turn a group key `{f: v}` into `{}` = "everything").
- Changing `selected_rows`, the clear button, footer handling.

## Approach

- `selection/groupKeys.ts`: `selectionGroupKeys(root, fields, grain?)` — a
  third argument, the grain fields (`null`/`undefined` entry → rule 0).
  `keyOf` for a leaf appends the grain fields missing from `fields`. With
  `fields` empty and `grain` non-empty the walk still runs (root's children are
  leaves). The pure module keeps no imports.
- `AgGridComponent` collector: reads the grain from the live column defs
  (`api.getColumns()` → `getColDef()` with `rowGroup` / `initialRowGroup`),
  alongside `api.getRowGroupColumns()` for the current grouping. If
  `getColDef()` turns out to reflect state rather than the declaration, read
  the declaration from the gridOptions `columnDefs` prop instead — the builder
  verifies which holds on AG Grid's version in the fork.

## Checks

- `groupKeys.check.ts` cases: a grain column ungrouped; grouping reordered;
  every grouping removed; a column outside the grain grouped (key carries the
  extra field); grain column without `field` → `null`.
- Random-tree invariant restated: the keys cover exactly the selected visible
  leaves **at grain granularity**.
- e2e (`test/test_grid_selection_group_keys.py` stand): regroup via
  `columns_state` (a grain column ungrouped) and tick one leaf → its key
  carries the ungrouped field.
- README (selection group keys section) and item 11 of the AG Grid upgrade
  checklist in the fork's CLAUDE.md updated.

## Calls made by the agent

- Field order inside a leaf key: current grouping, then the rest of the grain.
  Dict order carries no meaning; this order only reads naturally.
- Patch release 2.10.1: the only consumer of 2.10.0 group keys (hitapps
  web_app) has not adopted them yet.
