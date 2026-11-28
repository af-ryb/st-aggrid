"""Streamlit app: footer rows (subtotals, the grand total) are never selectable.

  0  grouped by `region`, subtotal footers and a bottom grand total, multi-row
     selection with click selection on. The "regroup" checkbox moves the
     grouping to `bucket` through a rerun, i.e. the live `updateGridOptions`
     path, which rebuilds every footer node.
  1  pivot mode: `region` -> `country` (two levels, so `region` has a
     subtotal footer), pivot on `bucket`.
  2  grand total pinned to the bottom, `hideDisabledCheckboxes` off, so a
     footer's checkbox is shown disabled rather than hidden.
  3  grouped with a grand total and no row selection at all.

Every selectable grid prints `selected_<i>=<n>`, the number of rows its
`selected_rows` returned.

Run standalone with:  streamlit run test/grid_footer_unselectable.py
"""

import pandas as pd
import streamlit as st

from st_aggrid import AgGrid

st.session_state.runs = st.session_state.get("runs", 0) + 1
st.text(f"runs={st.session_state.runs}")

df = pd.DataFrame(
    {
        "region": ["EU", "EU", "EU", "US", "US", "US"],
        "country": ["DE", "FR", "IT", "CA", "NY", "TX"],
        "bucket": [1, 2, 1, 1, 2, 2],
        "value": [10, 20, 30, 40, 50, 60],
    }
)

SELECTION = {
    "mode": "multiRow",
    "groupSelects": "descendants",
    "enableClickSelection": True,
    "hideDisabledCheckboxes": True,
    "headerCheckbox": False,
}

COMMON_OPTIONS = {
    "suppressColumnVirtualisation": True,
    "suppressRowVirtualisation": True,
    "animateRows": False,
    "groupDefaultExpanded": -1,
    "groupTotalRow": "bottom",
    "autoGroupColumnDef": {"cellRendererParams": {"suppressCount": True}},
}


def grouped_columns(group_by: str) -> list[dict]:
    return [
        {"field": "region", "rowGroup": group_by == "region", "hide": True},
        {"field": "bucket", "rowGroup": group_by == "bucket", "hide": True},
        {"field": "country"},
        {"field": "value", "aggFunc": "sum"},
    ]


def show(index: int, grid_options: dict) -> None:
    result = AgGrid(
        df,
        grid_options=grid_options,
        enable_enterprise_modules=True,
        update_on=["selectionChanged"],
        key=f"g{index}",
    )
    rows = result.selected_rows
    st.text(f"selected_{index}={0 if rows is None else len(rows)}")


st.subheader("0 — grouped, regroupable")
regroup = st.checkbox("regroup", key="regroup")
show(
    0,
    {
        **COMMON_OPTIONS,
        "grandTotalRow": "bottom",
        "rowSelection": SELECTION,
        "columnDefs": grouped_columns("bucket" if regroup else "region"),
    },
)

st.subheader("1 — pivot")
show(
    1,
    {
        **COMMON_OPTIONS,
        "grandTotalRow": "bottom",
        "rowSelection": SELECTION,
        "pivotMode": True,
        "pivotDefaultExpanded": -1,
        "columnDefs": [
            {"field": "region", "rowGroup": True},
            {"field": "country", "rowGroup": True},
            {"field": "bucket", "pivot": True},
            {"field": "value", "aggFunc": "sum"},
        ],
    },
)

st.subheader("2 — pinned grand total, disabled checkboxes shown")
show(
    2,
    {
        **COMMON_OPTIONS,
        "grandTotalRow": "pinnedBottom",
        "rowSelection": {**SELECTION, "hideDisabledCheckboxes": False},
        "columnDefs": grouped_columns("region"),
    },
)

st.subheader("3 — no row selection")
AgGrid(
    df,
    grid_options={
        **COMMON_OPTIONS,
        "grandTotalRow": "bottom",
        "columnDefs": grouped_columns("region"),
    },
    enable_enterprise_modules=True,
    key="g3",
)
