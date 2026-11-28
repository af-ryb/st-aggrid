import type {
  AgPublicEventType,
  GridApi,
  IToolbarItemComp,
  IToolbarItemParams,
} from "ag-grid-community"
import {
  DEFAULT_CLEAR_LABEL,
  ST_CLEAR_SELECTION,
  clearButtonState,
} from "./clearSelection"
import type { ClearSelectionHolder } from "./clearSelection"

/** What a caller may put in the item's `toolbarItemParams`. */
type ClearSelectionItemParams = { label?: string; tooltip?: string }

// `gridOptionsChanged` is typed internal, but it reaches api listeners: it
// comes only from ag-grid-react's prop path. The fork's own `updateGridOptions`
// path is carried by `modelUpdated` (from the unconditional
// `refreshClientSideRowModel("group")`, see AgGridComponent), so both stay.
const STATE_EVENTS: readonly AgPublicEventType[] = [
  "selectionChanged",
  "modelUpdated",
  "gridOptionsChanged" as AgPublicEventType,
]

/**
 * The native toolbar's "Clear selection" button, registered under
 * `components.stClearSelectionToolbarItem` (`registerClearSelectionItem`).
 *
 * Built from AG-Grid's own toolbar classes so the theme styles it, with the
 * theme's icon font for the glyph — no AG-Grid internal helper. Hidden while
 * the grid has no row selection, disabled while nothing is selected; both
 * re-read on `selectionChanged`, `modelUpdated` (rows replaced or regrouped)
 * and `gridOptionsChanged` (ag-grid-react's prop path; a live update adding
 * row selection arrives as `modelUpdated`). `parseGridOptions` normally drops
 * the item from a toolbar without row selection before it is built; hiding
 * here is a guard for any path that skips that parse.
 *
 * A click deselects everything — filtered-out rows included — and then calls
 * the per-mount holder `AgGridComponent` put in `context`, which sends
 * `stSelectionCleared` to Python. `deselectAll()`'s own `selectionChanged`
 * carries an `api*` source the collector drops, so a clear is one event.
 */
export class ClearSelectionToolbarItem implements IToolbarItemComp {
  private params!: IToolbarItemParams<any, any, ClearSelectionItemParams>
  private eGui!: HTMLDivElement
  private eButton!: HTMLButtonElement
  private eLabel!: HTMLSpanElement
  private readonly onStateEvent = () => this.applyState()
  private readonly onClick = () => this.clear()

  init(params: IToolbarItemParams<any, any, ClearSelectionItemParams>): void {
    this.params = params

    this.eGui = document.createElement("div")
    this.eGui.className = "ag-toolbar-button-wrapper"

    this.eButton = document.createElement("button")
    this.eButton.type = "button"
    this.eButton.className = "ag-toolbar-button"

    const eIcon = document.createElement("span")
    eIcon.className = "ag-icon ag-icon-cancel"
    eIcon.setAttribute("aria-hidden", "true")

    this.eLabel = document.createElement("span")
    this.eLabel.className = "ag-toolbar-button-label"

    this.eButton.append(eIcon, this.eLabel)
    this.eGui.appendChild(this.eButton)
    this.eButton.addEventListener("click", this.onClick)

    for (const name of STATE_EVENTS) params.api.addEventListener(name, this.onStateEvent)

    this.applyText()
    this.applyState()
  }

  getGui(): HTMLElement {
    return this.eGui
  }

  refresh(params: IToolbarItemParams<any, any, ClearSelectionItemParams>): boolean {
    this.params = params
    this.applyText()
    this.applyState()
    return true
  }

  destroy(): void {
    this.eButton?.removeEventListener("click", this.onClick)
    const api: GridApi | undefined = this.params?.api
    if (api && !api.isDestroyed()) {
      for (const name of STATE_EVENTS) api.removeEventListener(name, this.onStateEvent)
    }
  }

  private applyText(): void {
    const own = this.params.toolbarItemParams ?? {}
    const label = own.label ?? this.params.label ?? DEFAULT_CLEAR_LABEL
    const tooltip = own.tooltip ?? this.params.tooltip ?? label
    this.eLabel.textContent = label
    this.eButton.title = tooltip
    // The visible label is the accessible name; only an empty one needs help.
    if (label) this.eButton.removeAttribute("aria-label")
    else this.eButton.setAttribute("aria-label", tooltip)
  }

  private applyState(): void {
    const { api } = this.params
    if (api.isDestroyed()) return
    const state = clearButtonState(
      api.getGridOption("rowSelection"),
      api.getSelectedNodes().length
    )
    this.eGui.style.display = state === "hidden" ? "none" : ""
    this.eButton.disabled = state !== "enabled"
  }

  private clear(): void {
    const { api, context } = this.params
    if (api.isDestroyed()) return
    api.deselectAll()
    ;(context?.[ST_CLEAR_SELECTION] as ClearSelectionHolder | undefined)?.onClear()
    this.applyState()
  }
}
