/**
 * Which colDefs declare a row grouping, and in which order. Pure: no imports.
 *
 * Rules (the single place they live; `extractRowGroupColumns` and the
 * selection group keys' grain both use them):
 *  - a def with `children` is a column group: walk its children; a def without
 *    a `colId` or `field` is skipped
 *  - `rowGroupIndex` wins over `initialRowGroupIndex`, even when null
 *    (`"rowGroupIndex" in def`); a non-null index groups the column
 *  - otherwise `rowGroup` wins over `initialRowGroup` (`rowGroup: false` beats
 *    `initialRowGroup: true`); `=== true` groups the column
 *  - order: indexed columns by index, then unindexed in declaration order
 */

export interface GroupingColDef {
  colId?: string
  field?: string
  children?: GroupingColDef[]
  rowGroup?: boolean | null
  initialRowGroup?: boolean | null
  rowGroupIndex?: number | null
  initialRowGroupIndex?: number | null
}

export function declaredRowGroupDefs<T extends GroupingColDef>(
  defs: ReadonlyArray<T> | null | undefined,
): T[] {
  if (!defs || !Array.isArray(defs)) return []
  const found: { def: T; index: number }[] = []

  const walk = (list: ReadonlyArray<T>): void => {
    for (const def of list) {
      if (def.children && Array.isArray(def.children)) {
        walk(def.children as T[])
        continue
      }
      if (!(def.colId ?? def.field)) continue
      const index = "rowGroupIndex" in def ? def.rowGroupIndex : def.initialRowGroupIndex
      if (index != null) {
        found.push({ def, index })
        continue
      }
      const flag = "rowGroup" in def ? def.rowGroup : def.initialRowGroup
      if (flag === true) found.push({ def, index: Number.MAX_SAFE_INTEGER })
    }
  }

  walk(defs)
  // Array.prototype.sort is stable: unindexed columns keep declaration order
  return found.sort((a, b) => a.index - b.index).map((g) => g.def)
}
