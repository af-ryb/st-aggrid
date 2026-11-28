# Footer rows are never selectable — design

Date: 2026-11-28. Source: dash-ai design `dash-ai-LAYOUT-CROSS_FILTER_FORK_DESIGN.md`,
decision 5, slice row 1. Released together with slice row 2 (reset command) as 2.9.0.

## Intent

Ticking the grand-total row selects the root node, and with
`groupSelects: "descendants"` that is "select everything" — never a meaningful
selection. The consumer (hitapps web_app, cross-filter on the marketing grid)
blocks it today with hand-written JsCode: no checkbox on footer rows and Space
swallowed on their cells. Click selection is not blocked at all. The fork owns
grid behaviour, so it blocks the footer itself, for every grid, without a
declaration; the consumer then drops its JsCode (dash-ai slice row 3).

## Goals

- No footer row — the grand total and every group subtotal footer, pinned or
  not — can be selected by a user: not by its checkbox, not by Space, not by a
  click with `enableClickSelection`.
- Group rows and leaves select exactly as before.
- Holds after anything that rebuilds footer nodes (regrouping, new row data,
  pivot changes).
- No new option; nothing for a caller to turn on.

## Non-goals

- Programmatic selection (`node.setSelected` / `api.setNodesSelected` on a
  footer node) — the caller's own call, not guarded.
- Changing the meaning of the caller's `rowSelection.checkboxes`,
  `suppressKeyboardEvent` or `hideDisabledCheckboxes` (a constant
  `true` is re-expressed as a function returning `true`).
- `headerCheckbox` / select-all.

## Constraints (AG-Grid 36.1, verified in `main.cjs.js`)

- Footer nodes are created by the enterprise footer stage
  (`_createRowNodeFooter`): a subtotal is its group's `sibling` with
  `footer: true`; the grand total is the root's `sibling`. A footer node is
  reused while its group lives and destroyed on regroup.
- Selecting a footer is redirected to `primaryRow` (its group; the root for the
  grand total).
- Every user path — checkbox, Space, row click — enters
  `selectionSvc.handleSelectionEvent(event, rowNode)`, which returns early on
  `isRowSelectionBlocked(rowNode)`, i.e. on `!rowNode.selectable` **of the
  footer node itself**, before the redirect.
- `selectable` is recomputed only for nodes in `childrenAfterGroup` (and in
  `groupSelects: "descendants"` only for leaves), so a footer's flag is never
  reset by AG-Grid. A pinned grand total copies `selectable` from its
  `pinnedSibling`.
- `isRowSelectable` never sees footer nodes — which is why the consumer's pilot
  could not use it.

## Approaches

1. **Public options, as the consumer does** — compose `rowSelection.checkboxes`
   and `suppressKeyboardEvent` (in `defaultColDef` and `selectionColumnDef`)
   with the caller's values. Documented API only, but click selection stays
   open and three caller options have to be merged.
2. **Mark footer nodes unselectable** (chosen) — one rule closes checkbox,
   Space and click, and `hideDisabledCheckboxes` hides the checkbox for free.
   Rests on AG-Grid internals, guarded by an e2e test and an upgrade-checklist
   item, as `stRollup` is.

Rejected outright: a post-hoc `selectionChanged` guard that deselects the root
— a root selected because every group was ticked looks the same.

## Design

- On every `modelUpdated` (fires after each row-model refresh, including the
  first) the frontend walks the root and the group nodes and sets
  `selectable = false` on each `sibling` whose `footer` is true. Linear in the
  number of groups. Runs whether or not row selection is on: a footer is never
  selectable in any mode, and the cost is negligible.
- The checkbox follows the caller's `hideDisabledCheckboxes`: hidden with it,
  disabled without it.
- A checkbox already rendered before the flag is set is told by dispatching
  `selectableChanged` on the node.
- A checkbox built after the flag (`redrawRows` after a live update,
  scrolling a row back in) reads `selectable` only when
  `rowSelection.checkboxes` is a function. `true` (or missing) is therefore
  passed on as `() => true`; `false` stays a constant, because AG-Grid also
  reads `checkboxes` for truthiness to decide whether a selection column
  exists; a caller's own function is kept. The legacy string mode reads the
  colDef's `checkboxSelection` instead, so a `true` there (in `columnDefs`,
  their `children`, `defaultColDef`, `autoGroupColumnDef`) is wrapped the same
  way. Found by the e2e regroup test and the final review.
- A pinned grand total is its own node (`pinnedSibling`) and is marked with
  its footer.

## Guard

E2e (`test/test_grid_footer_unselectable.py` + app of the same name):

- grouped grid and pivot grid, each with `grandTotalRow` and `groupTotalRow`,
  plus a pinned grand total;
- `rowSelection` multiRow, `groupSelects: "descendants"`,
  `enableClickSelection: true`;
- footer rows: no checkbox with `hideDisabledCheckboxes`, a disabled one
  without; Space and click leave the selection empty;
- a group row and a leaf still select (the returned `selected_rows` match);
- after regrouping, footers are still unselectable.

## Docs

- `CLAUDE.md`, "When updating AG-Grid": a new item — footer nodes are outside
  `childrenAfterGroup` and the selection block checks the footer node's own
  `selectable`; guard: `test/test_grid_footer_unselectable.py`.
- `README.md`: one line on the behaviour where row selection is described.

## Left to the builder

- Where the listener lives (`AgGridComponent.tsx` or a small module under
  `src/utils/`), and whether the walk is a pure, `node`-checked helper.
- Exact e2e selectors, following `test/e2e_utils.py` and the row-index rule
  (read rows by `row-index`, not DOM order).
- No version bump here; 2.9.0 ships with slice row 2.
