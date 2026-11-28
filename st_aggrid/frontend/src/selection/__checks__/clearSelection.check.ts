/** Runnable check for `clearSelection.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/selection/__checks__/clearSelection.check.ts
 */
import assert from "node:assert/strict"
import {
  CLEAR_SELECTION_ITEM,
  clearButtonState,
  registerClearSelectionItem,
  withoutClearItemUnlessSelectable,
} from "../clearSelection.ts"

// --- hidden when selection is off ----------------------------------------------
for (const off of [undefined, null, false, ""]) {
  assert.equal(clearButtonState(off, 3), "hidden")
}

// --- disabled / enabled by count -------------------------------------------------
assert.equal(clearButtonState("multiple", 0), "disabled")
assert.equal(clearButtonState("single", 1), "enabled")
assert.equal(clearButtonState({ mode: "multiRow" }, 0), "disabled")
assert.equal(clearButtonState({ mode: "multiRow" }, 2), "enabled")

// --- registration ------------------------------------------------------------------
type Opts = { components?: Record<string, unknown> }
const C = () => null
assert.equal(registerClearSelectionItem<Opts>({}, C).components?.[CLEAR_SELECTION_ITEM], C)

// caller wins, and their other components stay
{
  const Mine = () => null
  const X = () => null
  const out = registerClearSelectionItem<Opts>(
    { components: { stClearSelectionToolbarItem: Mine, other: X } },
    C
  )
  assert.equal(out.components?.stClearSelectionToolbarItem, Mine)
  assert.equal(out.components?.other, X)
}

// other caller components kept alongside the item
{
  const X = () => null
  const out = registerClearSelectionItem<Opts>({ components: { other: X } }, C)
  assert.equal(out.components?.other, X)
  assert.equal(out.components?.[CLEAR_SELECTION_ITEM], C)
}


// --- the item leaves the toolbar of a grid without row selection ----------------
{
  const obj = { toolbarItem: CLEAR_SELECTION_ITEM, alignment: "right" }
  const toolbar = { alignment: "left", items: ["agFindToolbarItem", CLEAR_SELECTION_ITEM, obj] }

  // no selection: both forms removed, other items and keys kept, input untouched
  const stripped = withoutClearItemUnlessSelectable(toolbar, undefined) as typeof toolbar
  assert.deepEqual(stripped, { alignment: "left", items: ["agFindToolbarItem"] })
  assert.equal(toolbar.items.length, 3)

  // only the item declared: empty items, which AG-Grid does not display
  assert.deepEqual(
    withoutClearItemUnlessSelectable({ items: [CLEAR_SELECTION_ITEM] }, false),
    { items: [] }
  )

  // selection on: returned as given (same object)
  assert.equal(withoutClearItemUnlessSelectable(toolbar, { mode: "multiRow" }), toolbar)
  assert.equal(withoutClearItemUnlessSelectable(toolbar, "single"), toolbar)

  // no toolbar, or no items list: returned as given
  assert.equal(withoutClearItemUnlessSelectable(undefined, undefined), undefined)
  const noItems = { alignment: "right" }
  assert.equal(withoutClearItemUnlessSelectable(noItems, undefined), noItems)
}

console.log("OK")
