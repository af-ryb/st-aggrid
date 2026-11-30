"""`AgGridResult.selection_group_keys`: the minimal group-key cover of the
selection, end to end.

Rows are addressed by `row-index`, never by document order: AG-Grid positions
rows absolutely. The frame, and the maths turning keys back into grouping
tuples, live in `selection_group_keys_fixture.py`.

The pure walker is checked exhaustively under `node` (filters and aggregate
filters, randomised). These tests guard what that check can only assume of
AG-Grid: leaf group nodes keep their leaf rows in pivot mode; a filter on a
pivot result column hides groups through `childrenAfterAggFilter`; a
column filter narrows `childrenAfterFilter`. The invariant (tuples covered by
the keys == tuples of the selected leaves) is compared against `selected_rows`
only where no grid filter is active, where visible = all.
"""

import json
import re
import time
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from e2e_utils import StreamlitRunner
from selection_group_keys_fixture import GROUPING, ROWS, covered_tuples

ROOT_DIRECTORY = Path(__file__).parent.parent.absolute()
APP_FILE = ROOT_DIRECTORY / "test" / "grid_selection_group_keys.py"

PLAIN_GRID = 0
PIVOT_GRID = 1
FLAT_GRID = 2
UNCOLLECTED_GRID = 3
CLEAR_GRID = 4
REGROUPED_GRID = 5
INDEX_ONLY_GRID = 6

AUTO = '[col-id^="ag-Grid-AutoColumn"]'
SETTLE = 1.5


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP_FILE) as runner:
        yield runner


@pytest.fixture(autouse=True, scope="function")
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    page.get_by_role("img", name="Running...").is_hidden()
    page.wait_for_function(
        """() => {
          const grids = [...document.querySelectorAll('.ag-root-wrapper')];
          return grids.length >= 6
            && grids.every(g => g.querySelector('.ag-row[row-index="0"]') !== null)
            && document.querySelectorAll('[class*="st-key-g"] .ag-toolbar').length >= 1;
        }""",
        timeout=60000,
    )


def container(page: Page, index: int) -> Locator:
    return page.locator(f".st-key-g{index}")


def marker(page: Page, prefix: str) -> str:
    text = page.get_by_text(re.compile(rf"^{prefix}=")).first.inner_text()
    return text.split("=", 1)[1]


def eventually(check, timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while True:
        try:
            return check()
        except AssertionError:
            if time.monotonic() > deadline:
                raise
            time.sleep(0.1)


def wait_marker(page: Page, prefix: str, value: str) -> None:
    def check():
        got = marker(page, prefix)
        assert got == value, (prefix, got, value)

    eventually(check)


def wait_json(page: Page, prefix: str, expected) -> None:
    """Wait for a printed JSON marker to equal `expected`, compared as JSON."""

    def check():
        got = json.loads(marker(page, prefix))
        assert got == expected, (prefix, got, expected)

    eventually(check)


def settled_keys(page: Page, index: int):
    time.sleep(SETTLE)
    return json.loads(marker(page, f"keys_{index}"))


_ROW_INDEX = """
([key, colSelector, text, occurrence]) => {
  const g = document.querySelector(`.st-key-${key} .ag-root-wrapper`);
  let seen = 0;
  for (const cell of g.querySelectorAll(colSelector)) {
    if (cell.textContent.trim() === text) {
      if (seen++ === occurrence) {
        return cell.closest('.ag-row').getAttribute('row-index');
      }
    }
  }
  return null;
}
"""


def _row_index(page: Page, index: int, col: str, text: str, occurrence: int = 0) -> str:
    found = page.evaluate(_ROW_INDEX, [f"g{index}", col, text, occurrence])
    assert found is not None, f"grid {index}: no {col} cell {text!r}"
    return found


def row(page: Page, index: int, row_index: str) -> Locator:
    return container(page, index).locator(f'.ag-row[row-index="{row_index}"]')


def tick(page: Page, index: int, row_index: str) -> None:
    row(page, index, row_index).locator(".ag-selection-checkbox input").first.click()


def tick_group(page: Page, index: int, text: str, occurrence: int = 0) -> None:
    tick(page, index, _row_index(page, index, AUTO, text, occurrence))


def tick_leaf(page: Page, index: int, row_id: int) -> None:
    tick(page, index, _row_index(page, index, '[col-id="id"]', str(row_id)))


def expand_group(page: Page, index: int, text: str) -> None:
    r = row(page, index, _row_index(page, index, AUTO, text))
    r.locator(".ag-group-contracted").first.click()
    expect(r.locator(".ag-group-expanded").first).to_be_attached()
    time.sleep(0.5)  # the child rows render after the expand


def leaves_of(**where) -> int:
    return sum(
        all(dict(zip(["id", "region", "country", "install_date", "bucket", "value"], r))[k] == v
            for k, v in where.items())
        for r in ROWS
    )


# --- grid 0: plain grouping --------------------------------------------------


def test_whole_top_group_is_one_key(page: Page):
    tick_group(page, PLAIN_GRID, "EU")
    wait_json(page, "keys_0", [{"region": "EU"}])
    wait_marker(page, "rows_0", str(leaves_of(region="EU")))


def test_child_group_gives_two_pair_key(page: Page):
    tick_group(page, PLAIN_GRID, "FR")
    wait_json(page, "keys_0", [{"region": "EU", "country": "FR"}])
    wait_marker(page, "rows_0", "2")


def test_partial_group_gives_child_keys(page: Page):
    """EU: DE ticked whole, one FR leaf: EU is partial, so its children speak."""
    tick_group(page, PLAIN_GRID, "DE")
    tick_leaf(page, PLAIN_GRID, 4)
    wait_json(
        page,
        "keys_0",
        [{"region": "EU", "country": "DE"}, {"region": "EU", "country": "FR"}],
    )
    wait_marker(page, "rows_0", "3")


def test_null_group_key_is_null_not_empty_string(page: Page):
    """A NULL region: `null` in the key, as in `selected_rows`, never `""`."""
    tick_leaf(page, PLAIN_GRID, 9)
    wait_json(page, "keys_0", [{"region": None, "country": "XX"}])
    assert json.loads(marker(page, "tuples_0")) == [[None, "XX"]]
    tick_leaf(page, PLAIN_GRID, 10)
    wait_marker(page, "rows_0", "2")
    wait_json(page, "keys_0", [{"region": None}])


def test_column_filter_blocks_collapse(page: Page):
    """A `bucket` filter hides the B leaves; ticking EU selects all four of its
    leaves (selected_rows says 4) but the key may not widen past what shows."""
    box = container(page, PLAIN_GRID).locator('.ag-floating-filter[col-id="bucket"] input')
    box.fill("A")
    time.sleep(SETTLE)
    tick_group(page, PLAIN_GRID, "EU")
    wait_marker(page, "rows_0", "4")
    wait_json(
        page,
        "keys_0",
        [{"region": "EU", "country": "DE"}, {"region": "EU", "country": "FR"}],
    )


# --- grid 1: pivot -----------------------------------------------------------


def test_pivot_collapsed_keys_have_no_pivot_field(page: Page):
    tick_group(page, PIVOT_GRID, "EU")
    wait_json(page, "keys_1", [{"region": "EU"}])
    wait_marker(page, "rows_1", "4")
    assert "bucket" not in marker(page, "keys_1")


def test_pivot_date_group_key_equals_selected_rows(page: Page):
    expand_group(page, PIVOT_GRID, "EU")
    tick_group(page, PIVOT_GRID, "2026-01-02")
    wait_json(page, "keys_1", [{"region": "EU", "install_date": "2026-01-02"}])
    wait_marker(page, "rows_1", "2")
    assert json.loads(marker(page, "tuples_1")) == [["EU", "2026-01-02"]]


def test_pivot_value_filter_blocks_collapse(page: Page):
    """`A > 50` on a pivot result column hides EU / 2026-01-02 (A = 1): the
    aggregate filter, a `childrenAfterAggFilter` fact. EU can no longer
    collapse, and the hidden group's leaves are absent from the keys."""
    box = container(page, PIVOT_GRID).locator(
        '.ag-floating-filter[col-id*="A"][col-id*="value"] input'
    ).first
    box.fill("50")
    box.press("Enter")
    time.sleep(SETTLE)
    tick_group(page, PIVOT_GRID, "EU")
    wait_marker(page, "rows_1", "4")
    wait_json(page, "keys_1", [{"region": "EU", "install_date": "2026-01-01"}])


# --- the invariant, no grid filter: visible = all ---------------------------


def _assert_cover(page: Page, index: int) -> None:
    keys = json.loads(marker(page, f"keys_{index}"))
    tuples = {tuple(t) for t in json.loads(marker(page, f"tuples_{index}"))}
    assert covered_tuples(keys, GROUPING[index]) == tuples, (keys, tuples)


def test_keys_cover_selected_rows_without_filter_plain(page: Page):
    tick_group(page, PLAIN_GRID, "US", 0)  # region US, then a leaf elsewhere
    tick_leaf(page, PLAIN_GRID, 1)
    tick_leaf(page, PLAIN_GRID, 9)
    wait_marker(page, "rows_0", str(leaves_of(region="US") + 2))
    time.sleep(SETTLE)
    _assert_cover(page, PLAIN_GRID)


def test_keys_cover_selected_rows_without_filter_pivot(page: Page):
    tick_group(page, PIVOT_GRID, "US")
    expand_group(page, PIVOT_GRID, "EU")
    tick_group(page, PIVOT_GRID, "2026-01-01")
    wait_marker(page, "rows_1", str(leaves_of(region="US") + 2))
    time.sleep(SETTLE)
    _assert_cover(page, PIVOT_GRID)


# --- not applicable, not collected, cleared ----------------------------------


def test_no_grouping_is_none(page: Page):
    tick(page, FLAT_GRID, "0")
    wait_marker(page, "rows_2", "1")
    wait_marker(page, "keys_2", "null")


def test_not_collected_is_none_and_rows_unchanged(page: Page):
    tick_group(page, UNCOLLECTED_GRID, "EU")
    wait_marker(page, "rows_3", str(leaves_of(region="EU")))
    wait_marker(page, "keys_3", "null")


def test_clear_button_gives_empty_list(page: Page):
    tick_group(page, CLEAR_GRID, "EU")
    wait_json(page, "keys_4", [{"region": "EU"}])
    container(page, CLEAR_GRID).locator(".ag-toolbar .ag-toolbar-button").click()
    wait_json(page, "keys_4", [])
    wait_marker(page, "rows_4", "0")


# --- grid 5: declared grain differs from the live grouping -------------------


def test_regrouped_leaf_key_keeps_the_ungrouped_grain_field(page: Page):
    tick_leaf(page, REGROUPED_GRID, 1)
    wait_json(page, "keys_5", [{"region": "EU", "country": "DE"}])


def test_regrouped_whole_group_still_collapses(page: Page):
    tick_group(page, REGROUPED_GRID, "EU")
    wait_json(page, "keys_5", [{"region": "EU"}])
    wait_marker(page, "rows_5", str(leaves_of(region="EU")))


# --- grid 6: the declared grain includes an index-only grouping column -------


def test_index_only_grain_column_stays_in_the_leaf_key(page: Page):
    tick_leaf(page, INDEX_ONLY_GRID, 1)
    wait_json(page, "keys_6", [{"region": "EU", "country": "DE"}])
