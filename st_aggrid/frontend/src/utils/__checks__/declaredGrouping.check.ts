/** Runnable check for `declaredGrouping.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/utils/__checks__/declaredGrouping.check.ts
 */
import assert from "node:assert/strict"
import { declaredRowGroupDefs } from "../declaredGrouping.ts"

const ids = (defs: Parameters<typeof declaredRowGroupDefs>[0]) =>
  declaredRowGroupDefs(defs).map((d) => d.colId ?? d.field)

// rowGroup / initialRowGroup
assert.deepEqual(ids([{ field: "a", rowGroup: true }, { field: "b" }]), ["a"])
assert.deepEqual(ids([{ field: "a", initialRowGroup: true }]), ["a"])
// rowGroup: false beats initialRowGroup: true
assert.deepEqual(ids([{ field: "a", rowGroup: false, initialRowGroup: true }]), [])

// index-only columns are grouped
assert.deepEqual(ids([{ field: "a", initialRowGroupIndex: 1 }]), ["a"])
assert.deepEqual(ids([{ field: "a", rowGroupIndex: 0 }]), ["a"])

// rowGroupIndex wins over initialRowGroupIndex, even when null
assert.deepEqual(
  ids([{ field: "a", rowGroupIndex: null, initialRowGroupIndex: 1 }]),
  [],
)
assert.deepEqual(
  ids([{ field: "a", rowGroupIndex: 0, initialRowGroupIndex: 5 }, { field: "b", initialRowGroupIndex: 2 }]),
  ["a", "b"],
)

// indexed first by index, unindexed after in declaration order
assert.deepEqual(
  ids([
    { field: "u1", rowGroup: true },
    { field: "i2", initialRowGroupIndex: 2 },
    { field: "u2", initialRowGroup: true },
    { field: "i1", rowGroupIndex: 1 },
  ]),
  ["i1", "i2", "u1", "u2"],
)

// column groups are walked; colId beats field; defs without either are skipped
assert.deepEqual(
  ids([
    { children: [{ colId: "x", field: "f", rowGroup: true }, { rowGroup: true }] },
  ]),
  ["x"],
)

assert.deepEqual(ids(null), [])
assert.deepEqual(ids(undefined), [])
console.log("declaredGrouping.check.ts: ok")
