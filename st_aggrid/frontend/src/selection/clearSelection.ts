/**
 * State and registration for the toolbar's "Clear selection" item.
 *
 * Pure: imports nothing at runtime, so `__checks__/clearSelection.check.ts`
 * runs it under plain Node. The React item itself lives elsewhere and is
 * handed to `registerClearSelectionItem`.
 */

export const CLEAR_SELECTION_ITEM = "stClearSelectionToolbarItem"
export const CLEAR_SELECTION_EVENT = "stSelectionCleared"
export const CLEAR_SELECTION_SOURCE = "uiClearSelection"
/** Key in `gridOptions.context` that configures the item. */
export const ST_CLEAR_SELECTION = "stClearSelection"
export const DEFAULT_CLEAR_LABEL = "Clear selection"

export type ClearButtonState = "hidden" | "disabled" | "enabled"

/** hidden when rowSelection is undefined/null/false/""; otherwise enabled iff
 *  selectedCount > 0. */
export function clearButtonState(
  rowSelection: unknown,
  selectedCount: number
): ClearButtonState {
  if (rowSelection === undefined || rowSelection === null || rowSelection === false || rowSelection === "") {
    return "hidden"
  }
  return selectedCount > 0 ? "enabled" : "disabled"
}

/** Sets `gridOptions.components[CLEAR_SELECTION_ITEM]` unless the caller
 *  supplied one (their choice wins, logged under `debug`, like
 *  `registerAggFunc`). Mutates and returns `gridOptions`. */
export function registerClearSelectionItem<T extends { components?: Record<string, unknown> }>(
  gridOptions: T,
  component: unknown,
  debug: boolean = false
): T {
  const supplied = gridOptions.components ?? {}
  if (CLEAR_SELECTION_ITEM in supplied) {
    if (debug) {
      console.log(
        `[st_aggrid] gridOptions.components["${CLEAR_SELECTION_ITEM}"] was ` +
          `supplied by the caller and overrides the built-in item.`
      )
    }
  } else {
    gridOptions.components = { ...supplied, [CLEAR_SELECTION_ITEM]: component }
  }
  return gridOptions
}

export type ClearSelectionHolder = { onClear: () => void }
