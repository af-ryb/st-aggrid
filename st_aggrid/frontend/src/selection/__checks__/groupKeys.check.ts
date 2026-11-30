/** Runnable check for `groupKeys.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/selection/__checks__/groupKeys.check.ts
 */
import assert from "node:assert/strict"
import { selectionGroupKeys, type KeyTreeNode } from "../groupKeys.ts"

type Row = Record<string, unknown>
interface TreeOpts {
  selected?: (row: Row) => boolean
  /** leaf hidden by a column/quick filter (childrenAfterFilter) */
  hidden?: (row: Row) => boolean
  /** group hidden by aggregate filtering, given its path of raw values */
  aggHidden?: (path: unknown[]) => boolean
  /** how a grouping column buckets a row (a keyCreator); default: raw value */
  bucket?: (row: Row, field: string) => string
  /** footer and pinned nodes (selected!) added to every children list */
  junk?: boolean
}

const junkNodes = (level: number): KeyTreeNode[] => [
  { level, group: true, footer: true, isSelected: () => true },
  { level, rowPinned: "bottom", isSelected: () => true },
]

/** Group rows the way AG-Grid's client-side model does. */
function tree(
  rows: Row[],
  fields: string[],
  { selected = () => false, hidden = () => false, aggHidden, bucket, junk }: TreeOpts = {},
): KeyTreeNode {
  const b = bucket ?? ((r: Row, f: string) => String(r[f]))
  const leafOf = (row: Row): KeyTreeNode => ({
    level: fields.length,
    data: row,
    isSelected: () => selected(row),
  })
  const build = (rs: Row[], depth: number, path: unknown[]): KeyTreeNode => {
    const leaves = rs.map(leafOf)
    let children: KeyTreeNode[]
    if (depth === fields.length) {
      children = leaves.filter((_, i) => !hidden(rs[i]))
    } else {
      const buckets = new Map<string, Row[]>()
      for (const r of rs) {
        const k = b(r, fields[depth])
        buckets.set(k, [...(buckets.get(k) ?? []), r])
      }
      children = []
      for (const sub of buckets.values()) {
        const g = build(sub, depth + 1, [...path, sub[0][fields[depth]]])
        // AG-Grid drops groups with no visible leaf
        if ((g.childrenAfterFilter ?? []).some((c) => !c.footer && c.rowPinned == null))
          children.push(g)
      }
    }
    const node: KeyTreeNode = {
      level: depth - 1,
      group: true,
      allLeafChildren: leaves,
      childrenAfterFilter: junk ? [...children, ...junkNodes(depth)] : children,
      isSelected: () => undefined, // a group's tri-state: must never be read
    }
    return Object.assign(node, { path })
  }
  const root = build(rows, 0, [])
  // second pass: apply aggHidden to each parent's list
  if (aggHidden) {
    const walk = (n: KeyTreeNode & { path?: unknown[] }) => {
      const kids = n.childrenAfterFilter ?? []
      for (const k of kids) if (k.group && !k.footer) walk(k)
      n.childrenAfterAggFilter = kids.filter(
        (k: KeyTreeNode & { path?: unknown[] }) =>
          !(k.group && !k.footer && k.path && aggHidden(k.path)),
      )
    }
    walk(root)
  }
  return root
}

const F = ["region", "country"]
const D1 = "2026-01-01"
const D2 = "2026-01-02"
const rows = (): Row[] => [
  { region: "EU", country: "DE", id: 1, install_date: D1 },
  { region: "EU", country: "DE", id: 2, install_date: D1 },
  { region: "EU", country: "FR", id: 3, install_date: D2 },
  { region: "US", country: "US", id: 4, install_date: D2 },
  { region: "US", country: "US", id: 5, install_date: D1 },
  { region: null, country: null, id: 6, install_date: D1 },
]
const ids = (...n: number[]) => (r: Row) => n.includes(r.id as number)

// --- not applicable: no grouping, or a grouping column without a field (rule 0, 1) ---
assert.equal(selectionGroupKeys(tree(rows(), F), []), null)
assert.equal(selectionGroupKeys(tree(rows(), F), ["region", undefined]), null)
assert.equal(selectionGroupKeys(tree(rows(), F), [null, "country"]), null)
// no root yet: grouping applies, nothing selected
assert.deepEqual(selectionGroupKeys(null, ["region"]), [])

// --- nothing selected -> [] (rule 2) -------------------------------------------------
assert.deepEqual(selectionGroupKeys(tree(rows(), F), F), [])

// --- one leaf -> its full-grain key (rule 3) ------------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1) }), F),
  [{ region: "EU", country: "DE" }],
)

// --- both DE leaves: one deduplicated key (rule 6) -------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2) }), F),
  [{ region: "EU", country: "DE" }],
)

// --- a fully selected group collapses to its own key ------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3) }), F),
  [{ region: "EU" }],
)

// --- collapsed group plus a partial one, in tree order ---------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3, 4) }), F),
  [{ region: "EU" }, { region: "US", country: "US" }],
)

// --- a leaf hidden by a filter blocks the collapse and contributes nothing (rule 7) -----
assert.deepEqual(
  selectionGroupKeys(
    tree(rows(), F, { selected: ids(1, 2, 3), hidden: ids(3) }),
    F,
  ),
  [{ region: "EU", country: "DE" }],
)

// --- a group hidden only via childrenAfterAggFilter counts as hidden --------------------
{
  const t = tree(rows(), F, {
    selected: ids(1, 2, 3),
    aggHidden: (p) => p[0] === "EU" && p[1] === "FR",
  })
  assert.deepEqual(selectionGroupKeys(t, F), [{ region: "EU", country: "DE" }])
}

// --- NULL stays null, never "" (rule 4) -------------------------------------------------
// (the lone null leaf is its whole region group, so it collapses to {region: null})
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(6) }), F),
  [{ region: null }],
)
// full grain: a null region/country leaf with an unselected sibling
{
  const t = tree(
    [{ region: null, country: null, id: 1 }, { region: null, country: "X", id: 2 }],
    F,
    { selected: ids(1) },
  )
  assert.deepEqual(selectionGroupKeys(t, F), [{ region: null, country: null }])
}
// a missing field reads as null
{
  const t = tree([{ region: "EU", id: 1 }], ["region", "country"], { selected: () => true })
  assert.deepEqual(selectionGroupKeys(t, F), [{ region: "EU" }])
}

// --- falsy raw values survive verbatim --------------------------------------------------
for (const v of [0, false, ""]) {
  const t = tree([{ region: v, country: v, id: 1 }], F, { selected: () => true })
  const keys = selectionGroupKeys(t, F)!
  assert.equal(keys.length, 1)
  assert.equal(Object.is(keys[0].region, v), true)
}
{
  const t = tree(
    [{ region: 0, id: 1 }, { region: false, id: 2 }, { region: "", id: 3 }],
    ["region"],
    { selected: () => true },
  )
  assert.deepEqual(selectionGroupKeys(t, ["region"]), [
    { region: 0 },
    { region: false },
    { region: "" },
  ])
}

// --- non-uniform raw values under one group (a keyCreator) never collapse (rule 5) ------
{
  const t = tree(
    [{ region: "2026-01-05", id: 1 }, { region: "2026-01-06", id: 2 }],
    ["region"],
    { selected: () => true, bucket: () => "2026-01" },
  )
  assert.deepEqual(selectionGroupKeys(t, ["region"]), [
    { region: "2026-01-05" },
    { region: "2026-01-06" },
  ])
}

// --- footer and pinned nodes never emit (rule 8) ----------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1), junk: true }), F),
  [{ region: "EU", country: "DE" }],
)
assert.deepEqual(selectionGroupKeys(tree(rows(), F, { junk: true }), F), [])

// --- key property order follows fields --------------------------------------------------
{
  const R = ["country", "region"]
  const keys = selectionGroupKeys(tree(rows(), R, { selected: ids(1) }), R)!
  assert.deepEqual(Object.keys(keys[0]), ["country", "region"])
  const one = selectionGroupKeys(tree(rows(), R, { selected: ids(1, 2, 3, 4, 5) }), R)!
  assert.deepEqual(one, [{ country: "DE" }, { country: "FR" }, { country: "US" }])
}

// --- a single leaf under a deepest group ------------------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(3) }), F),
  [{ region: "EU", country: "FR" }],
)

// --- grain: a grain column ungrouped -> leaf keys keep it; group keys do not ---------
{
  const t = tree(rows(), ["region"], { selected: ids(1) })
  assert.deepEqual(selectionGroupKeys(t, ["region"], F), [{ region: "EU", country: "DE" }])
  const whole = tree(rows(), ["region"], { selected: ids(1, 2, 3, 4) })
  assert.deepEqual(selectionGroupKeys(whole, ["region"], F), [
    { region: "EU" },
    { region: "US", country: "US" },
  ])
}
// --- grain: grouping reordered -> current fields first, nothing lost -----------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), ["country", "region"], { selected: ids(1) }), ["country", "region"], F),
  [{ country: "DE", region: "EU" }],
)
// --- grain: every grouping removed -> leaf keys over the grain, not null -------------
{
  const rs = [
    ...rows(),
    { region: null, country: "XX", id: 9, install_date: D1 },
  ]
  assert.deepEqual(
    selectionGroupKeys(tree(rs, [], { selected: ids(1, 9) }), [], F),
    [{ region: "EU", country: "DE" }, { region: null, country: "XX" }],
  )
}
// --- grain: grouped by a column outside it -> the extra field rides along ------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), ["install_date"], { selected: ids(1) }), ["install_date"], F),
  [{ install_date: D1, region: "EU", country: "DE" }],
)
// --- grain: a grain column without a field -> null; both empty -> null ---------------
assert.equal(selectionGroupKeys(tree(rows(), ["region"]), ["region"], ["region", undefined]), null)
assert.equal(selectionGroupKeys(tree(rows(), []), [], []), null)
// --- grain == grouping: identical to 2.10.0 ------------------------------------------
assert.deepEqual(
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3, 4) }), F, F),
  selectionGroupKeys(tree(rows(), F, { selected: ids(1, 2, 3, 4) }), F),
)

// --- invariant: keys select exactly the visible selected leaves -------------------------
{
  let seed = 12345
  const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 2 ** 32)
  const pick = <T>(xs: T[]) => xs[Math.floor(rnd() * xs.length)]
  const tuple = (r: Row, fs: string[]) => JSON.stringify(fs.map((f) => r[f] ?? null))
  for (let n = 0; n < 200; n++) {
    const grain = ["a", "b", "c"].slice(0, 2 + Math.floor(rnd() * 2))
    // current grouping: a random-order subset of the grain, possibly empty
    const fields = grain.filter(() => rnd() < 0.6).sort(() => rnd() - 0.5)
    const domain = [null, 0, "x", "y"]
    const rs: Row[] = Array.from({ length: 3 + Math.floor(rnd() * 12) }, () =>
      Object.fromEntries(grain.map((f) => [f, pick(domain)])),
    )
    const sel = new Set(rs.filter(() => rnd() < 0.6))
    const hid = new Set(rs.filter(() => rnd() < 0.2))
    const useAgg = rnd() < 0.5
    const aggDrop = new Set<string>()
    if (useAgg) {
      for (const r of rs)
        if (rnd() < 0.15) aggDrop.add(JSON.stringify(fields.slice(0, 1 + Math.floor(rnd() * (fields.length))).map((f) => r[f] ?? null)))
    }
    const root = tree(rs, fields, {
      selected: (r) => sel.has(r),
      hidden: (r) => hid.has(r),
      aggHidden: useAgg ? (p) => aggDrop.has(JSON.stringify(p.map((v) => v ?? null))) : undefined,
    })
    // reference walker: visible leaves via the final child lists
    const visible: Row[] = []
    const walk = (nd: KeyTreeNode) => {
      for (const k of nd.childrenAfterAggFilter ?? nd.childrenAfterFilter ?? []) {
        if (k.footer || k.rowPinned != null) continue
        if (k.group) walk(k)
        else visible.push(k.data as Row)
      }
    }
    walk(root)
    const expected = new Set(visible.filter((r) => sel.has(r)).map((r) => tuple(r, grain)))
    const keys = selectionGroupKeys(root, fields, grain)!
    const matched = new Set(
      rs
        .filter((r) =>
          keys.some((k) => Object.entries(k).every(([f, v]) => (r[f] ?? null) === v)),
        )
        .map((r) => tuple(r, grain)),
    )
    assert.deepEqual([...matched].sort(), [...expected].sort(), `tree ${n}`)
    assert.equal(new Set(keys.map((k) => JSON.stringify(k))).size, keys.length, `dedup ${n}`)
  }
}

// --- a huge non-collapsing group must not overflow the stack (no spread of its keys) ----
{
  const N = 200_000
  const rows: Row[] = Array.from({ length: N }, (_, i) => ({ region: "EU", id: i }))
  const leaves: KeyTreeNode[] = rows.map((r, i) => ({
    level: 1,
    data: r,
    isSelected: () => i !== 0,
  }))
  const group: KeyTreeNode = {
    level: 0,
    group: true,
    allLeafChildren: leaves,
    childrenAfterFilter: leaves,
    isSelected: () => undefined,
  }
  const root: KeyTreeNode = {
    level: -1,
    group: true,
    allLeafChildren: leaves,
    childrenAfterFilter: [group],
    isSelected: () => undefined,
  }
  const t0 = Date.now()
  assert.deepEqual(selectionGroupKeys(root, ["region"]), [{ region: "EU" }], "200k leaves, one unticked")
  assert.ok(Date.now() - t0 < 2000, "large group stays fast")
}
