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
  return 1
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
