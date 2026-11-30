/**
 * The group keys of a selection, from the live row tree. Pure: no imports.
 *
 * Rules (docs/superpowers/specs/2026-11-30-selection-group-keys-design.md):
 *  0. a grouping column without a field -> null (not applicable)
 *  1. no grouping -> null;  2. nothing selected -> []
 *  3. walk the visible child lists (childrenAfterAggFilter, else
 *     childrenAfterFilter); a group that is fully selected, fully visible and
 *     raw-uniform emits its own key and is not descended, a visible selected
 *     leaf emits its full-grain key
 *  4. a key is `{field: raw value}` over the grouping columns down to the
 *     node's level; undefined reads as null
 *  5. raw-uniform: every leaf holds the same raw value (===) per key field
 *  6. keys are deduplicated, first-seen order
 *  7. leaves hidden by a filter contribute nothing
 *  8. footer, pinned and root nodes never emit
 *  9. leaf selection is `isSelected() === true` on non-group nodes only
 */

export type GroupKey = Record<string, unknown>

export interface KeyTreeNode {
  /** root = -1; a group's grouping depth is `level + 1` */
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

interface Walk {
  keys: GroupKey[]
  visibleSelected: number
  visibleCount: number
}

const raw = (node: KeyTreeNode, field: string): unknown => node.data?.[field] ?? null

/** `fields`: row-group columns' colDef.field, outermost first; a
 *  `null`/`undefined` entry = a grouping column without a field (rule 0). */
export function selectionGroupKeys(
  root: KeyTreeNode | null | undefined,
  fields: ReadonlyArray<string | null | undefined>,
): GroupKey[] | null {
  if (fields.length === 0) return null
  const names: string[] = []
  for (const f of fields) {
    if (f == null) return null
    names.push(f)
  }
  if (!root) return []

  const keyOf = (node: KeyTreeNode, depth: number): GroupKey => {
    const key: GroupKey = {}
    for (const f of names.slice(0, depth)) key[f] = raw(node, f)
    return key
  }

  const visit = (node: KeyTreeNode): Walk => {
    if (!node.group) {
      const selected = node.isSelected() === true
      return {
        keys: selected ? [keyOf(node, names.length)] : [],
        visibleSelected: selected ? 1 : 0,
        visibleCount: 1,
      }
    }
    const keys: GroupKey[] = []
    const ids = new Set<string>()
    let visibleSelected = 0
    let visibleCount = 0
    for (const child of node.childrenAfterAggFilter ?? node.childrenAfterFilter ?? []) {
      if (child.footer || child.rowPinned != null) continue
      const w = visit(child)
      // no spread: a huge child list would overflow the call stack; dedup here
      // so a non-collapsing group passes up only its distinct keys
      for (const k of w.keys) {
        const id = JSON.stringify(Object.entries(k))
        if (ids.has(id)) continue
        ids.add(id)
        keys.push(k)
      }
      visibleSelected += w.visibleSelected
      visibleCount += w.visibleCount
    }
    const depth = node.level + 1
    const leaves = node.allLeafChildren ?? []
    if (
      depth > 0 &&
      visibleSelected > 0 &&
      visibleSelected === visibleCount &&
      visibleCount === leaves.length &&
      uniform(leaves, names.slice(0, depth))
    ) {
      return { keys: [keyOf(leaves[0], depth)], visibleSelected, visibleCount }
    }
    return { keys, visibleSelected, visibleCount }
  }

  const seen = new Set<string>()
  const out: GroupKey[] = []
  for (const key of visit(root).keys) {
    const id = JSON.stringify(Object.entries(key))
    if (seen.has(id)) continue
    seen.add(id)
    out.push(key)
  }
  return out
}

function uniform(leaves: KeyTreeNode[], names: string[]): boolean {
  return names.every((f) => leaves.every((l) => raw(l, f) === raw(leaves[0], f)))
}
