# Selection group keys — design

Date: 2026-11-30. Source: dash-ai design `dash-ai-LAYOUT-CROSS_FILTER_FORK_DESIGN.md`,
decisions 2 and 3, slice row 1 (cut of 2026-11-30). Release: 2.10.0 (minor).

## Intent

A cross-filtering consumer (hitapps web_app, marketing pivot grid) turns the
grid's selection into a filter on neighbouring blocks. Today it collects
`getSelectedRows` and derives the filter keys from the leaves itself: a ticked
group ships every leaf under it, the payload grows with the leaf count, the
leaves ride along with every later rerun, and a large group selection runs
into BigQuery's query-parameter limit.

The fork can answer the question the consumer actually asks — *which groups
are selected* — directly: a minimal cover of the selection, as
`{field: raw value}` keys over the row-grouping columns. The payload then
grows with the number of ticked groups, not leaves, and the consumer can drop
`getSelectedRows` from `collect`.

## Goals

- `collect=["stGetSelectionGroupKeys", ...]` makes every collect carry the
  selection's group keys; `AgGridResult.selection_group_keys` returns them.
- A group whose every leaf is selected and visible yields **one** key at its
  level: its ancestors' grouping fields plus its own.
- A partially selected group yields the keys of its selected descendants,
  recursively.
- The value in a key is the **raw** value of the source row under that
  grouping column — `leaf.data[field]` exactly as `getSelectedRows` returns
  it. Not the cell label, not `valueFormatter`, not `keyCreator`, not AG-Grid's
  group key (`node.key`, a string; `null` → `""`). Dates therefore travel in
  the same form as in `selected_rows`, and a NULL stays `null`.
- **Invariant** (the dash-ai raw-value contract): the keys **cover the same
  set of full-grain tuples** as the visible selected leaves. Expand each key
  to the grouping tuples of the visible leaves it matches; the union must
  equal the set of grouping tuples of the visible selected leaves. Literal
  equality with leaf-derived keys is not the contract: a collapsed key is
  shorter by design. A divergence is a bug.
- Works the same in pivot mode (`pivotMode: true`) — pivot columns never enter
  a key.
- Grids that do not ask for it see no change: `selected_rows`, the collect
  list default (`["getSelectedRows"]`), and the programmatic-source filter
  are untouched.

## Non-goals

- Changing `selected_rows` or its default collection.
- Selection by cell click; restoring the selection after a full page reload;
  a Python-side clear command (dash-ai non-goals).
- Server-side / infinite row models — client-side row model only.
- Translating keys into filters (date grains → ranges, `null_label`, domain
  checks): the consumer's job (web_app slice row 2).

## Rules

Let *grouping* be the active row-group columns, outermost first.

**Visible** means reached from the root through the grid's final filtered
child lists, **after aggregate filtering**: `childrenAfterAggFilter`, falling
back to `childrenAfterFilter` where the aggregate stage did not set it.
Column/quick filters write `childrenAfterFilter`, but aggregate filtering
writes `childrenAfterAggFilter` later and leaves `childrenAfterFilter`
untouched. Aggregate filtering means a filter on a pivot result column,
which in pivot mode filters leaf groups by default, or `groupAggFiltering`.
The target consumer is a pivot grid, so a group hidden by a pivot-column
filter must count as hidden. This follows from dash-ai decision 3: a key
never widens past what the reader sees.

0. **A grouping column without `colDef.field`** (a `valueGetter`-only
   column) makes the whole result **`None`** (not applicable), with a
   `console.warn` under `debug`. Such a column has no raw value to put in a
   key. Dropping its pair could collapse a group to `{}`, which a consumer
   reads as "no constraint", the widest selection possible. Writing
   `field: null` would read as "the NULL group", which is also wrong.
   `None` sends the consumer back to `selected_rows`.

1. **No grouping → `None`.** Not `[]`: the consumer must tell "not
   applicable" from "nothing selected". (Before any collect with the method
   ran, the property is also `None` — same as `color_scale_state`.)
2. **Nothing selected → `[]`.**
3. Walk from the root over the visible child lists (above). For a
   group node *G*:
   - *G* is **fully selected** iff every leaf in `G.allLeafChildren` is
     selected **and** every one of them is visible (none hidden by a column,
     quick or aggregate filter). If so, and *G* is **raw-uniform** (rule 5), emit `key(G)`
     and do not descend.
   - Otherwise descend into G's visible children.
   - A visible selected **leaf** emits `key(leaf)`: its raw values over all
     grouping columns.
4. `key(node)` = for each grouping column at or above the node's level:
   `field → leaf.data[field]` (any leaf under the node; rule 5 makes the choice
   immaterial). The field name is the column's `colDef.field` (rule 0
   guarantees it exists). A leaf whose `data` lacks the field reads as `null`:
   a missing source value is a NULL, as in `selected_rows`.
5. **Raw-uniform**: all leaves of *G* hold the same raw value (`===`, with
   `null`/`undefined` both read as `null`) for every grouping field in
   `key(G)`. A `keyCreator` or `valueGetter` on a grouping column can make
   leaves of one group differ (e.g. raw dates grouped by month); such a group
   is never collapsed — descend, so the invariant still holds.
6. Keys are **deduplicated**, first-seen order kept (tree order). A partially
   selected deepest group whose selected leaves all yield its own key
   therefore yields that key once — exactly what deriving from leaves gives.
7. Selected leaves hidden by the grid filter contribute nothing (dash-ai
   decision 3: a group key must not widen the selection beyond what the
   reader sees). Note this is *narrower* than `selected_rows`, which still
   contains them.
8. Footer, pinned, and the root node never emit keys (footers are already
   unselectable, PR #12).
9. Leaf selection is read with `node.isSelected() === true` on leaves only —
   never a group's tri-state `isSelected()`, whose meaning depends on
   `groupSelects`.

`undefined` values are serialised as `null`; keys are plain JSON objects
`{field: value}`.

## Design

### Pure module `frontend/src/selection/groupKeys.ts`

Import-free, structural node interface (like `rollupKey.ts`'s `KeyNode`):
`level`, `group`, `footer`, `rowPinned`, `data`, `isSelected()`,
`allLeafChildren`, `childrenAfterFilter`, `childrenAfterAggFilter`,
`rowGroupColumn`. Exports one
function, e.g. `selectionGroupKeys(root, groupFields): Key[] | null`, where
`groupFields` is the ordered list of `{field}` for the active row-group
columns (the caller resolves them from `api.getRowGroupColumns()`).

"Passes the filter" for rule 3 is computed by the walk itself, not read from a
node flag: a leaf is visible iff it is reached through `childrenAfterFilter`
from the root through the visible lists. Fully-selected check = `allLeafChildren.length` equals the count
of selected leaves reached under *G* through the visible lists, and every
leaf of `allLeafChildren` is selected. (Builder may restructure; the rule is
the contract.)

Exercised by `selection/__checks__/groupKeys.check.ts`, run with plain
`node`, on hand-built trees covering every rule above, including the
invariant checked against a leaf-derivation reference implementation in the
same file.

### Collector (`AgGridComponent.tsx`)

New `extraCollectors` entry `stGetSelectionGroupKeys →
{key: "selectionGroupKeys", read: () => selectionGroupKeys(api root,
fields)}`. The root comes from the live grid API (client-side row model root
node); the reader must not throw on a destroyed or not-yet-ready grid —
return `null`.

No new event: keys ride whatever triggers the consumer already uses
(`selectionChanged`, `stSelectionCleared`, …). `stSelectionCleared` already
posts after `deselectAll()`, so the keys it carries are `[]` (or `None`
without grouping).

### Python

- `AgGridResult.selection_group_keys -> Optional[List[Dict[str, Any]]]`,
  reading `grid_state["selectionGroupKeys"]`, docstring stating rules 1, 2, 7
  and the raw-value contract.
- Export a constant for the collect name (as with
  `CLEAR_SELECTION_TOOLBAR_ITEM`), e.g. `SELECTION_GROUP_KEYS`.
- No validation change in `AgGrid` — `collect` names are free-form today.

### Docs and release

- README: section next to the clear-selection item — what a key is, minimal
  cover, raw value, the filter rule, `None` vs `[]`, pivot.
- Fork `CLAUDE.md`: new pure module in the tree and the `__checks__` list; a
  checklist item for AG-Grid upgrades naming the internals relied on
  (`allLeafChildren`, `childrenAfterFilter`, `childrenAfterAggFilter` set
  only by the aggregate stage, `rowGroupColumn`, leaf
  `isSelected()`); guard = the new e2e test.
- Version 2.10.0 in both `pyproject.toml` files; rebuilt bundle; tag via
  `scripts/release.sh` after merge.

## Tests

- `groupKeys.check.ts` (pure): no grouping; nothing selected; one leaf;
  whole group at each level; partial group → children keys; all leaves of a
  deepest group selected one by one → one key; filter hides a sibling →
  no collapse; filter hides a selected leaf → it is absent; aggregate
  filter hides a leaf group (only `childrenAfterAggFilter` differs) → no
  collapse of its parent, its leaves absent; grouping column without field →
  `None`; non-uniform raw
  values → descend; `null` values; dedup order; footers ignored; the
  invariant against the reference on randomised trees.
- e2e `test/test_grid_selection_group_keys.py` + app
  `test/grid_selection_group_keys.py`, grids with `groupSelects:
  "descendants"` and checkbox selection:
  1. plain grouping two levels: tick a whole top group → one key of one pair;
     tick one child group → key of two pairs; tick leaves.
  2. pivot mode (marketing shape: two row groups + a pivot column) — same
     expectations, no pivot field in any key.
  3. a date grouping column and a NULL group: values equal those in
     `selected_rows`, `null` not `""`.
  4. grid filter hiding part of a ticked group: no collapse, hidden ticked
     leaves absent. In the pivot grid, the same through a filter on a pivot
     result (value) column, the aggregate filter.
  5. invariant: for each scenario, the full-grain tuples covered by the keys
     == the tuples of the visible selected leaves. The reference set comes
     from the grid's own post-filter tree, e.g. `forEachNodeAfterFilter`
     or a page-side walk via `page.evaluate`, not from `selected_rows`
     plus a filter model, which cannot see aggregate filtering. The
     builder chooses how.
  6. clear-selection button → `[]`; grid without grouping → `None`; grid not
     collecting the method → property `None`, `selected_rows` unchanged.
- Full `uv run pytest` green; the existing selection/footer/clear-selection
  suites untouched.

## Approaches considered

- **Chosen — pure walk over leaves in the fork, opt-in collector.** Explicit
  rules, testable under `node`, no behaviour change for others.
- Group tri-state `isSelected()` instead of counting leaves — rejected: its
  meaning depends on `groupSelects` (`descendants` vs `filteredDescendants`)
  and cannot express the filter rule.
- Keys from `node.key` (AG-Grid group key) — rejected: stringified, `null` →
  `""`, `keyCreator` applied; breaks the raw-value contract.
- Change `selected_rows` to group keys under grouping — rejected in the dash-ai
  design (decision 2): behaviour change for every consumer, major release.
- Derive keys in Python from `selected_rows` — status quo; the leaves still
  travel, which is the problem.

## Calls made in this spec (not discussed with the owner)

- `None` without grouping vs `[]` with nothing selected.
- Non-uniform raw values (keyCreator / valueGetter on a grouping column) →
  no collapse, descend.
- Field name = `colDef.field`. A grouping column without a field makes
  the result `None` (rule 0). A field missing from a leaf's data reads as
  `null`.
- "Visible" includes aggregate filtering (`childrenAfterAggFilter`). This
  follows from decision 3, raised by the builder check.
- The invariant is coverage of full-grain tuples, not literal key equality.
- Under `groupSelects: "self"` the keys are `[]` (only leaves are read):
  documented in the README, not handled. The consumer uses
  `"descendants"`.
- Names: collect method `stGetSelectionGroupKeys`, result key
  `selectionGroupKeys`, property `selection_group_keys`, constant
  `SELECTION_GROUP_KEYS`.
- Invariant compared against *visible* selected leaves, since
  `selected_rows` includes leaves hidden by the filter.
