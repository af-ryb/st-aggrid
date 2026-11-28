"""The built-in "Clear selection" native-toolbar item.

Pure Python, no ``streamlit`` import. The frontend registers the item under the
same name; the two must agree.
"""

#: Name of the toolbar item. Listed in ``toolbar["items"]`` as a bare string or
#: as ``{"toolbarItem": CLEAR_SELECTION_TOOLBAR_ITEM, ...}``.
CLEAR_SELECTION_TOOLBAR_ITEM: str = "stClearSelectionToolbarItem"


def declares_clear_selection(toolbar: object) -> bool:
    """True when ``toolbar`` lists the clear-selection item.

    ``toolbar`` is the native toolbar dict; anything that is not a dict with a
    list under ``"items"`` declares nothing.
    """
    if not isinstance(toolbar, dict):
        return False
    items = toolbar.get("items")
    if not isinstance(items, list):
        return False
    for item in items:
        if item == CLEAR_SELECTION_TOOLBAR_ITEM:
            return True
        if (
            isinstance(item, dict)
            and item.get("toolbarItem") == CLEAR_SELECTION_TOOLBAR_ITEM
        ):
            return True
    return False
