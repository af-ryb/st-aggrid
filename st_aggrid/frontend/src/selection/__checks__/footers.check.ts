/** Runnable check for `footers.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/selection/__checks__/footers.check.ts
 *
 * Node 22 strips the types, so the walk is tested without a JS test runner.
 * What needs a live grid is in `test/test_grid_footer_unselectable.py`.
 */
import assert from "node:assert/strict"
import {
  dynamicCheckboxes,
  markFootersUnselectable,
  type FooterHost,
  type FooterNode,
} from "../footers.ts"

function footer(): FooterNode & { events: string[] } {
  const events: string[] = []
  return {
    footer: true,
    selectable: true,
    events,
    dispatchRowEvent: (type) => {
      events.push(type)
    },
  }
}

// --- group subtotal marked ---------------------------------------------------
{
  const sub = footer()
  const group: FooterHost = { sibling: sub }
  assert.equal(markFootersUnselectable([group]), 1)
  assert.equal(sub.selectable, false)
  assert.deepEqual(sub.events, ["selectableChanged"])
}

// --- root footer reached through a leaf --------------------------------------
{
  const total = footer()
  const root: FooterHost = { sibling: total }
  const leaf: FooterHost = { parent: root }
  assert.equal(markFootersUnselectable([leaf]), 1)
  assert.equal(total.selectable, false)
}

// --- non-footer sibling untouched --------------------------------------------
{
  const other: FooterNode = { footer: false, selectable: true }
  assert.equal(markFootersUnselectable([{ sibling: other }]), 0)
  assert.equal(other.selectable, true)
}

// --- idempotent ----------------------------------------------------------------
{
  const sub = footer()
  const nodes: FooterHost[] = [{ sibling: sub }]
  assert.equal(markFootersUnselectable(nodes), 1)
  assert.equal(markFootersUnselectable(nodes), 0)
  assert.deepEqual(sub.events, ["selectableChanged"])
}

// --- shared parent counted once -----------------------------------------------
{
  const total = footer()
  const root: FooterHost = { sibling: total }
  assert.equal(markFootersUnselectable([{ parent: root }, { parent: root }]), 1)
  assert.deepEqual(total.events, ["selectableChanged"])
}

// --- missing dispatchRowEvent tolerated ----------------------------------------
{
  const bare: FooterNode = { footer: true, selectable: true }
  assert.equal(markFootersUnselectable([{ sibling: bare }]), 1)
  assert.equal(bare.selectable, false)
}

// --- no sibling, no parent -------------------------------------------------------
assert.equal(markFootersUnselectable([{}, { sibling: null, parent: null }]), 0)

// --- pinned copy of a footer marked with it ------------------------------------
{
  const pinned = footer()
  const total = { ...footer(), pinnedSibling: pinned }
  assert.equal(markFootersUnselectable([{ sibling: total }]), 2)
  assert.equal(pinned.selectable, false)
  assert.deepEqual(pinned.events, ["selectableChanged"])
}

// --- dynamicCheckboxes: a constant becomes a function of the same value --------
// AG-Grid reads a row's `selectable` when it builds a checkbox only if
// `checkboxes` is a function; with a constant, a re-created footer row shows one.
{
  for (const [given, expected] of [
    [undefined, true],
    [true, true],
    [false, false],
  ] as const) {
    const out = dynamicCheckboxes({ mode: "multiRow", checkboxes: given })
    assert.equal(typeof out.checkboxes, "function")
    assert.equal((out.checkboxes as unknown as () => boolean)(), expected)
    assert.equal(out.mode, "multiRow")
  }
  const callerFn = () => false
  const kept = { mode: "multiRow", checkboxes: callerFn }
  assert.equal(dynamicCheckboxes(kept), kept)
  const input = { mode: "singleRow" }
  dynamicCheckboxes(input)
  assert.deepEqual(input, { mode: "singleRow" })
  for (const junk of [undefined, null, "multiple", 7]) {
    assert.equal(dynamicCheckboxes(junk), junk)
  }
}
