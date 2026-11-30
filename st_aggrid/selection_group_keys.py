"""The ``collect`` method name for the selected-group-keys read.

Pure Python, no ``streamlit`` import. The frontend registers the collector
under the same name; the two must agree.
"""

#: Name to list in ``AgGrid(collect=[...])``. The result is read back as
#: ``AgGridResult.selection_group_keys``.
SELECTION_GROUP_KEYS: str = "stGetSelectionGroupKeys"
