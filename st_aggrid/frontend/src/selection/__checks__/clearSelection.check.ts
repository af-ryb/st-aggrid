/** Runnable check for `clearSelection.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/selection/__checks__/clearSelection.check.ts
 */
import assert from "node:assert/strict"
import {
  CLEAR_SELECTION_ITEM,
  clearButtonState,
  registerClearSelectionItem,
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

console.log("OK")
