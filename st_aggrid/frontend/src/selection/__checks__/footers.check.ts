/** Runnable check for `footers.ts`. Run it with:
 *
 *     node st_aggrid/frontend/src/selection/__checks__/footers.check.ts
 *
 * Node 22 strips the types, so the walk is tested without a JS test runner.
 * What needs a live grid is in `test/test_grid_footer_unselectable.py`.
 */
import assert from "node:assert/strict"
import { markFootersUnselectable, type FooterHost, type FooterNode } from "../footers.ts"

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
