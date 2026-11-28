/**
 * Footer rows (group subtotals and the grand total) are never selectable.
 *
 * AG-Grid redirects a footer's selection to its `primaryRow` — the group, or
 * the root for the grand total — so ticking the grand total with
 * `groupSelects: "descendants"` selects everything. `isRowSelectable` cannot
 * stop it: AG-Grid evaluates it only for nodes in `childrenAfterGroup`, and a
 * footer is not one of them. What every user path (checkbox, Space, row
 * click) does check, before the redirect, is the footer node's own
 * `selectable` flag (`isRowSelectionBlocked`). This walk clears that flag.
 *
 * Pure: imports nothing, so `__checks__/footers.check.ts` runs it under plain
 * Node. The node shape is AG-Grid's `RowNode` internals (`sibling`, `parent`,
 * `dispatchRowEvent`), guarded by `test/test_grid_footer_unselectable.py`.
 */

export type FooterNode = {
  footer?: boolean
  selectable: boolean
  dispatchRowEvent?: (type: "selectableChanged") => void
  /** A pinned grand total is a separate node that copies `selectable` from
   *  this one only when AG-Grid recomputes it — which it never does here. */
  pinnedSibling?: FooterNode | null
}

export type FooterHost = {
  sibling?: FooterNode | null
  parent?: FooterHost | null
}

function mark(node: FooterNode | null | undefined): number {
  if (!node || node.footer !== true || node.selectable === false) return 0
  node.selectable = false
  // A checkbox already painted listens for this event; a bare field write
  // would leave it visible and enabled.
  node.dispatchRowEvent?.("selectableChanged")
  return 1 + mark(node.pinnedSibling)
}

/** Marks the footer sibling of every node and of its parent unselectable.
 *  Returns how many footers changed. Idempotent. The parent covers the grand
 *  total, whose host — the root — is never among the displayed nodes. */
export function markFootersUnselectable(nodes: Iterable<FooterHost>): number {
  let changed = 0
  for (const node of nodes) {
    changed += mark(node.sibling)
    changed += mark(node.parent?.sibling)
  }
  return changed
}

/** `rowSelection` with a constant `checkboxes` (or none) turned into a
 *  function returning the same value; anything else is returned as given.
 *
 *  AG-Grid's checkbox reads its row's `selectable` when it is built only if
 *  `checkboxes` is a function. With a constant, every footer row re-created
 *  after the mark (`redrawRows`, scrolling back into view) shows a checkbox —
 *  inert, since the click is still blocked, but visible. Same value, so the
 *  caller's choice stands. A caller's own function is kept untouched. */
export function dynamicCheckboxes<T>(rowSelection: T): T {
  if (rowSelection === null || typeof rowSelection !== "object") return rowSelection
  const current = (rowSelection as { checkboxes?: unknown }).checkboxes
  if (typeof current === "function") return rowSelection
  const value = current ?? true
  return { ...rowSelection, checkboxes: () => value }
}
