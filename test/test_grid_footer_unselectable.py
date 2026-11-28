"""Footer rows are never selectable — by checkbox, Space or click.

Rows are located by a cell's text and addressed by `row-index`, never by
document order: AG-Grid positions rows absolutely, and a probe written against
DOM order produced a false result in this repo once already. "Selects nothing"
is read twice: no `.ag-row-selected` in the grid, and the app's
`selected_<i>=0` after the selection event would have rerun it.

Guards the AG-Grid internals the fork relies on (see CLAUDE.md, "When updating
AG-Grid"): footer nodes are outside `childrenAfterGroup`, and the selection
block checks the footer node's own `selectable`.
"""

import re
import time
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page

from e2e_utils import StreamlitRunner

ROOT_DIRECTORY = Path(__file__).parent.parent.absolute()
APP_FILE = ROOT_DIRECTORY / "test" / "grid_footer_unselectable.py"

GROUPED_GRID = 0
PIVOT_GRID = 1
PINNED_GRID = 2
PLAIN_GRID = 3
NO_CHECKBOX_GRID = 4
LEGACY_GRID = 5
FLAT_GRID = 6

AUTO = '[col-id^="ag-Grid-AutoColumn"]'
SETTLE = 1.5  # longer than a selection event's rerun round trip


@pytest.fixture(autouse=True, scope="module")
def streamlit_app():
    with StreamlitRunner(APP_FILE) as runner:
        yield runner


@pytest.fixture(autouse=True, scope="function")
def go_to_app(page: Page, streamlit_app: StreamlitRunner):
    page.goto(streamlit_app.server_url)
    page.get_by_role("img", name="Running...").is_hidden()
    page.wait_for_function(
        "() => document.querySelectorAll('.ag-root-wrapper').length >= 7",
        timeout=60000,
    )
    # Grids 0-5 label their grand total "Total" in the auto-group column;
    # grid 6 has no grouping, so its total is found by the footer class.
    page.wait_for_function(
        """() => {
          const grids = [...document.querySelectorAll('.ag-root-wrapper')];
          return grids.slice(0, 6).every(g => [...g.querySelectorAll('.ag-row')]
                   .some(r => r.textContent.trim().startsWith('Total')))
            && grids[6].querySelector('.ag-row-footer') !== null;
        }""",
        timeout=60000,
    )


def grid(page: Page, index: int) -> Locator:
    return page.locator(".ag-root-wrapper").nth(index)


_ROW_INDEX = """
([gridIndex, colSelector, text]) => {
  const g = document.querySelectorAll('.ag-root-wrapper')[gridIndex];
  for (const cell of g.querySelectorAll(colSelector)) {
    if (cell.textContent.trim() === text) {
      return cell.closest('.ag-row').getAttribute('row-index');
    }
  }
  return null;
}
"""


def row_index(page: Page, index: int, text: str, col: str = AUTO) -> str:
    found = page.evaluate(_ROW_INDEX, [index, col, text])
    assert found is not None, f"grid {index}: no {col} cell {text!r}"
    return found


def row(page: Page, index: int, text: str, col: str = AUTO) -> Locator:
    """Every container's element of the row (left, centre, right share it)."""
    return grid(page, index).locator(
        f'.ag-row[row-index="{row_index(page, index, text, col)}"]'
    )


def cell(page: Page, index: int, text: str, col: str = AUTO) -> Locator:
    return row(page, index, text, col).locator(col).first


def checkbox(page: Page, index: int, text: str) -> Locator:
    return row(page, index, text).locator(".ag-selection-checkbox")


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


def assert_nothing_selected(page: Page, index: int) -> None:
    time.sleep(SETTLE)
    assert grid(page, index).locator(".ag-row-selected").count() == 0
    assert marker(page, f"selected_{index}") == "0"


def assert_selected(page: Page, index: int, count: int) -> None:
    eventually(lambda: _assert_equal(marker(page, f"selected_{index}"), str(count)))


def _assert_equal(a, b) -> None:
    assert a == b, (a, b)


@pytest.mark.parametrize("index", [GROUPED_GRID, PIVOT_GRID])
def test_footer_rows_have_no_checkbox(page: Page, index: int):
    for label in ("Total", "Total EU", "Total US"):
        boxes = checkbox(page, index, label)
        assert all(not boxes.nth(i).is_visible() for i in range(boxes.count())), label
    assert checkbox(page, index, "EU").first.is_visible()


def test_footer_checkbox_disabled_without_hide(page: Page):
    box = checkbox(page, PINNED_GRID, "Total EU").first.locator("input")
    assert box.is_disabled()
    assert not checkbox(page, PINNED_GRID, "EU").first.locator("input").is_disabled()


@pytest.mark.parametrize("index", [GROUPED_GRID, PIVOT_GRID, PINNED_GRID])
def test_click_on_footer_selects_nothing(page: Page, index: int):
    cell(page, index, "Total").click()
    cell(page, index, "Total EU").click()
    assert_nothing_selected(page, index)


@pytest.mark.parametrize("label", ["Total", "Total EU"])
def test_space_on_footer_selects_nothing(page: Page, label: str):
    # Focus without a click: a click is itself a selection path here
    # (`enableClickSelection`), and a second toggle would hide the first.
    cell(page, GROUPED_GRID, label).focus()
    page.keyboard.press("Space")
    assert_nothing_selected(page, GROUPED_GRID)


def test_group_row_still_selects(page: Page):
    checkbox(page, GROUPED_GRID, "EU").first.click()
    assert_selected(page, GROUPED_GRID, 3)


def test_shift_range_over_footer_selects_only_leaves(page: Page):
    country = '[col-id="country"]'
    cell(page, GROUPED_GRID, "IT", country).click()
    assert_selected(page, GROUPED_GRID, 1)
    cell(page, GROUPED_GRID, "CA", country).click(modifiers=["Shift"])
    assert_selected(page, GROUPED_GRID, 2)
    for label in ("EU", "US", "Total EU", "Total"):
        assert "ag-row-selected" not in (row(page, GROUPED_GRID, label).first.get_attribute("class") or "")


def test_regroup_keeps_footers_unselectable(page: Page):
    runs = int(marker(page, "runs"))
    page.get_by_test_id("stWidgetLabel").get_by_text("regroup").click()
    eventually(lambda: _assert_equal(int(marker(page, "runs")) > runs, True))
    eventually(lambda: row_index(page, GROUPED_GRID, "Total 1"))
    cell(page, GROUPED_GRID, "Total").click()
    cell(page, GROUPED_GRID, "Total 1").click()
    assert_nothing_selected(page, GROUPED_GRID)
    # "Total 1" is a new footer node; "Total" is the same node, its row only
    # redrawn — both checkboxes are built after the mark.
    for label in ("Total 1", "Total"):
        boxes = checkbox(page, GROUPED_GRID, label)
        assert all(not boxes.nth(i).is_visible() for i in range(boxes.count())), label


def footer_checkboxes_visible(page: Page, index: int) -> int:
    return page.evaluate(
        """(gridIndex) => {
          const g = document.querySelectorAll('.ag-root-wrapper')[gridIndex];
          return [...g.querySelectorAll('.ag-row-footer .ag-selection-checkbox')]
            .filter(c => getComputedStyle(c).display !== 'none'
                         && !c.classList.contains('ag-invisible')).length;
        }""",
        index,
    )


def test_legacy_mode_footer_checkboxes_stay_hidden_after_a_live_update(page: Page):
    assert footer_checkboxes_visible(page, LEGACY_GRID) == 0
    runs = int(marker(page, "runs"))
    page.get_by_test_id("stWidgetLabel").get_by_text("regroup").click()
    eventually(lambda: _assert_equal(int(marker(page, "runs")) > runs, True))
    eventually(lambda: row_index(page, LEGACY_GRID, "Total 1"))
    time.sleep(SETTLE)
    assert footer_checkboxes_visible(page, LEGACY_GRID) == 0
    cell(page, LEGACY_GRID, "Total").click()
    assert_nothing_selected(page, LEGACY_GRID)


def test_checkboxes_off_means_no_selection_column(page: Page):
    g = grid(page, NO_CHECKBOX_GRID)
    assert g.locator('[col-id="ag-Grid-SelectionColumn"]').count() == 0
    assert g.locator(".ag-selection-checkbox:visible").count() == 0
    cell(page, NO_CHECKBOX_GRID, "Total").click()
    assert_nothing_selected(page, NO_CHECKBOX_GRID)


def test_grand_total_without_grouping_selects_nothing(page: Page):
    total = grid(page, FLAT_GRID).locator(".ag-row-footer")
    boxes = total.locator(".ag-selection-checkbox")
    assert all(not boxes.nth(i).is_visible() for i in range(boxes.count()))
    total.locator('[col-id="value"]').first.click()
    assert_nothing_selected(page, FLAT_GRID)


def test_grid_without_selection_renders(page: Page):
    assert row(page, PLAIN_GRID, "Total").count() >= 1
    assert page.locator('[data-testid="stException"]').count() == 0
