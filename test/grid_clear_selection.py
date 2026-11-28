"""Streamlit app: the native toolbar's "Clear selection" item.

  0  flat, multi-row selection, the item declared by name. `update_on` names
     only `filterChanged` — neither the item's event nor `selectionChanged` —
     so a tick does not rerun the app and a clear reaches Python only because
     the item always sends `stSelectionCleared`. `name` has a text filter with
     a floating filter. The "drop rows" checkbox reruns with a frame lacking
     the first two rows; rows are keyed by `name` (`getRowId`), so a ticked
     first row is really gone — the positional auto id would hand its
     selection to the row that took its place.
  1  grouped by `region`, `groupSelects: "descendants"`, the item declared as
     an object: right-aligned, labelled "Reset". `update_on` names
     `selectionChanged`, so a clear must still rerun exactly once.
  2  no `rowSelection`, the item declared. The "select rows" checkbox reruns
     adding multi-row selection (the live `updateGridOptions` path).

Each grid prints `event_<i>=<result.event_name>` and `selected_<i>=<n>`, the
number of rows its `selected_rows` returned; the page prints `runs=<n>`.

Run standalone with:  streamlit run test/grid_clear_selection.py
"""

import pandas as pd
import streamlit as st

from st_aggrid import AgGrid, JsCode

st.session_state.runs = st.session_state.get("runs", 0) + 1
st.text(f"runs={st.session_state.runs}")

df = pd.DataFrame(
    {
        "name": ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot"],
        "region": ["EU", "EU", "EU", "US", "US", "US"],
        "value": [10, 20, 30, 40, 50, 60],
    }
)

COMMON_OPTIONS = {
    "suppressColumnVirtualisation": True,
    "suppressRowVirtualisation": True,
    "animateRows": False,
}


def report(index: int, result) -> None:
    rows = result.selected_rows
    st.text(f"event_{index}={result.event_name}")
    st.text(f"selected_{index}={0 if rows is None else len(rows)}")


st.subheader("0 — flat, the event is not in update_on")
drop = st.checkbox("drop rows", key="drop")
report(
    0,
    AgGrid(
        df.iloc[2:] if drop else df,
        grid_options={
            **COMMON_OPTIONS,
            "rowSelection": {"mode": "multiRow"},
            "getRowId": JsCode("(params) => params.data.name"),
            "columnDefs": [
                {"field": "name", "filter": "agTextColumnFilter", "floatingFilter": True},
                {"field": "region"},
                {"field": "value"},
            ],
        },
        toolbar={"items": ["stClearSelectionToolbarItem"]},
        enable_enterprise_modules=True,
        update_on=["filterChanged"],
        allow_unsafe_jscode=True,
        key="g0",
    ),
)

st.subheader("1 — grouped, right-aligned, custom label")
report(
    1,
    AgGrid(
        df,
        grid_options={
            **COMMON_OPTIONS,
            "groupDefaultExpanded": -1,
            "rowSelection": {"mode": "multiRow", "groupSelects": "descendants"},
            "autoGroupColumnDef": {"cellRendererParams": {"suppressCount": True}},
            "columnDefs": [
                {"field": "region", "rowGroup": True, "hide": True},
                {"field": "name"},
                {"field": "value"},
            ],
        },
        toolbar={
            "items": [
                {
                    "toolbarItem": "stClearSelectionToolbarItem",
                    "alignment": "right",
                    "toolbarItemParams": {"label": "Reset"},
                }
            ]
        },
        enable_enterprise_modules=True,
        update_on=["selectionChanged"],
        key="g1",
    ),
)

st.subheader("2 — no row selection until the checkbox adds it")
select_rows = st.checkbox("select rows", key="select_rows")
grid2_options = {
    **COMMON_OPTIONS,
    "columnDefs": [{"field": "name"}, {"field": "region"}, {"field": "value"}],
}
if select_rows:
    grid2_options["rowSelection"] = {"mode": "multiRow"}
report(
    2,
    AgGrid(
        df,
        grid_options=grid2_options,
        toolbar={"items": ["stClearSelectionToolbarItem"]},
        enable_enterprise_modules=True,
        update_on=["selectionChanged"],
        key="g2",
    ),
)
