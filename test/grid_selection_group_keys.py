"""Streamlit app: `AgGridResult.selection_group_keys` against a fixed frame.

The frame lives in `selection_group_keys_fixture.py` (the test imports it too).
Every grid has `rowSelection = multiRow` with `groupSelects: "descendants"`.

  0  grouping `region -> country`, expanded, floating text filter on `bucket`.
  1  pivot: row groups `region -> install_date`, pivot on `bucket`, `sum` of
     `value`, collapsed (`pivotDefaultExpanded: 0`); pivot result columns have
     a number filter with a floating filter.
  2  no grouping.
  3  grouping `region`, collected WITHOUT `SELECTION_GROUP_KEYS`.
  4  grouping `region -> country` and the native clear-selection item.
  5  declared `region -> country`, live grouping `region` only (the reader
     ungrouped `country`): a leaf key keeps the declared grain.
  6  like 5, but `country` declares its grouping by `initialRowGroupIndex`
     only (no `rowGroup`).

Each grid prints `keys_<i>=<json>`, `rows_<i>=<n>` and `tuples_<i>=<json>`:
the sorted grouping tuples of its `selected_rows` (grids 0, 1, 3, 4).

Run standalone with:  streamlit run test/grid_selection_group_keys.py
"""

import json

import streamlit as st

from selection_group_keys_fixture import GROUPING, frame, tuples_of_rows
from st_aggrid import AgGrid, CLEAR_SELECTION_TOOLBAR_ITEM, JsCode, SELECTION_GROUP_KEYS

st.session_state.runs = st.session_state.get("runs", 0) + 1
st.text(f"runs={st.session_state.runs}")

df = frame()

SELECTION = {"mode": "multiRow", "groupSelects": "descendants"}

COMMON_OPTIONS = {
    "suppressColumnVirtualisation": True,
    "suppressRowVirtualisation": True,
    "animateRows": False,
    "rowHeight": 28,
    "rowSelection": SELECTION,
    "getRowId": JsCode("(params) => String(params.data.id)"),
    "autoGroupColumnDef": {"cellRendererParams": {"suppressCount": True}},
}

LEAF_COLUMNS = [
    {"field": "id"},
    {"field": "install_date"},
    {"field": "value"},
]


def show(index: int, grid_options: dict, collect=None, height: int = 600, **kwargs) -> None:
    result = AgGrid(
        df,
        grid_options={**COMMON_OPTIONS, **grid_options},
        enable_enterprise_modules=True,
        collect=collect if collect is not None else ["getSelectedRows", SELECTION_GROUP_KEYS],
        update_on=["selectionChanged", "filterChanged"],
        allow_unsafe_jscode=True,
        height=height,
        key=f"g{index}",
        **kwargs,
    )
    selected = result.selected_rows
    rows = [] if selected is None else selected.to_dict("records")
    st.text(f"keys_{index}={json.dumps(result.selection_group_keys)}")
    st.text(f"rows_{index}={len(rows)}")
    if index in GROUPING:
        tuples = sorted(
            tuples_of_rows(rows, GROUPING[index]), key=lambda t: [str(v) for v in t]
        )
        st.text(f"tuples_{index}={json.dumps(tuples)}")


st.subheader("0 — region -> country")
show(
    0,
    {
        "groupDefaultExpanded": -1,
        "columnDefs": [
            {"field": "region", "rowGroup": True, "hide": True},
            {"field": "country", "rowGroup": True, "hide": True},
            {"field": "id"},
            {"field": "install_date"},
            {"field": "bucket", "filter": "agTextColumnFilter", "floatingFilter": True},
            {"field": "value"},
        ],
    },
)

st.subheader("1 — pivot, region -> install_date, pivot on bucket")
show(
    1,
    {
        "pivotMode": True,
        "pivotDefaultExpanded": 0,
        "groupDefaultExpanded": 0,
        "defaultColDef": {
            "filter": "agNumberColumnFilter",
            "filterParams": {"defaultOption": "greaterThan"},
            "floatingFilter": True,
        },
        "columnDefs": [
            {"field": "region", "rowGroup": True},
            {"field": "install_date", "rowGroup": True},
            {"field": "bucket", "pivot": True},
            {"field": "value", "aggFunc": "sum"},
        ],
    },
)

st.subheader("2 — no grouping")
show(2, {"columnDefs": [{"field": "id"}, {"field": "region"}, {"field": "country"}]})

st.subheader("3 — grouped, keys not collected")
show(
    3,
    {
        "groupDefaultExpanded": -1,
        "columnDefs": [{"field": "region", "rowGroup": True, "hide": True}, *LEAF_COLUMNS],
    },
    collect=["getSelectedRows"],
)

st.subheader("4 — region -> country, clear selection")
show(
    4,
    {
        "groupDefaultExpanded": -1,
        "columnDefs": [
            {"field": "region", "rowGroup": True, "hide": True},
            {"field": "country", "rowGroup": True, "hide": True},
            *LEAF_COLUMNS,
        ],
    },
    toolbar={"items": [CLEAR_SELECTION_TOOLBAR_ITEM]},
)

st.subheader("5 — declared region -> country, live region only")
show(
    5,
    {
        "groupDefaultExpanded": -1,
        "columnDefs": [
            {"field": "region", "rowGroup": True, "hide": True},
            {"field": "country", "rowGroup": True, "hide": True},
            *LEAF_COLUMNS,
        ],
    },
    columns_state=[{"colId": "country", "rowGroup": False}],
    columns_state_mode="merge",
)

st.subheader("6 — index-only declared grain, live region only")
show(
    6,
    {
        "groupDefaultExpanded": -1,
        "columnDefs": [
            {"field": "region", "rowGroup": True, "hide": True},
            {"field": "country", "initialRowGroupIndex": 1, "hide": True},
            *LEAF_COLUMNS,
        ],
    },
    columns_state=[{"colId": "country", "rowGroup": False}],
    columns_state_mode="merge",
)
