"""The native toolbar's "Clear selection" item (`stClearSelectionToolbarItem`).

Rows are addressed by `row-index`, never by document order: AG-Grid positions
rows absolutely. The button is found as `.ag-toolbar .ag-toolbar-button`
inside the grid's own `st-key-*` container.

Grid 0 subscribes to `filterChanged` only, so a tick does not rerun the app:
the proof that a clear reached Python is `event_0=stSelectionCleared` with
`selected_0=0`, and a filter change is what lets Python see a non-empty
selection first.

Guards the AG-Grid internals the item rests on (see CLAUDE.md, "When updating
AG-Grid"): a string toolbar item resolves through `gridOptions.components`,
and `deselectAll()` clears filtered-out rows and dispatches its own
`selectionChanged` with an `api*` source the collector drops.
"""

import re
import time
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, expect

from e2e_utils import StreamlitRunner

ROOT_DIRECTORY = Path(__file__).parent.parent.absolute()
APP_FILE = ROOT_DIRECTORY / "test" / "grid_clear_selection.py"

FLAT_GRID = 0
GROUPED_GRID = 1
NO_SELECTION_GRID = 2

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
        """() => {
          const grids = [...document.querySelectorAll('.ag-root-wrapper')];
          return grids.length >= 3
            && grids.every(g => g.querySelector('.ag-row[row-index="0"]') !== null)
            && document.querySelectorAll('.ag-toolbar').length >= 2;
        }""",
        timeout=60000,
    )


def container(page: Page, index: int) -> Locator:
    return page.locator(f".st-key-g{index}")


def button(page: Page, index: int) -> Locator:
    return container(page, index).locator(".ag-toolbar .ag-toolbar-button")


def row(page: Page, index: int, row_index: str) -> Locator:
    return container(page, index).locator(f'.ag-row[row-index="{row_index}"]')


def tick(page: Page, index: int, row_index: str) -> None:
    row(page, index, row_index).locator(".ag-selection-checkbox input").first.click()


_GROUP_ROW_INDEX = """
([key, text]) => {
  const g = document.querySelector(`.st-key-${key} .ag-root-wrapper`);
  for (const cell of g.querySelectorAll('[col-id^="ag-Grid-AutoColumn"]')) {
    if (cell.textContent.trim() === text) {
      return cell.closest('.ag-row').getAttribute('row-index');
    }
  }
  return null;
}
"""


def group_row_index(page: Page, index: int, text: str) -> str:
    found = page.evaluate(_GROUP_ROW_INDEX, [f"g{index}", text])
    assert found is not None, f"grid {index}: no group row {text!r}"
    return found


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


def _assert_equal(a, b) -> None:
    assert a == b, (a, b)


def wait_marker(page: Page, prefix: str, value: str) -> None:
    eventually(lambda: _assert_equal(marker(page, prefix), value))


def selected_count(page: Page, index: int) -> int:
    return container(page, index).locator(".ag-row-selected").count()


def displayed_rows(page: Page, index: int) -> int:
    """Distinct `row-index` values: each row has one element per container."""
    return page.evaluate(
        """(key) => new Set([...document.querySelectorAll(`.st-key-${key} .ag-row[row-index]`)]
                         .map(r => r.getAttribute('row-index'))).size""",
        f"g{index}",
    )


def name_filter(page: Page, text: str) -> None:
    box = container(page, FLAT_GRID).locator(
        '.ag-floating-filter[col-id="name"] input'
    )
    box.fill(text)


def test_button_disabled_until_a_row_is_ticked(page: Page):
    b = button(page, FLAT_GRID)
    expect(b).to_be_visible()
    expect(b).to_be_disabled()
    tick(page, FLAT_GRID, "0")
    expect(b).to_be_enabled()


def test_clear_reports_an_empty_selection_without_update_on(page: Page):
    tick(page, FLAT_GRID, "0")
    tick(page, FLAT_GRID, "1")
    eventually(lambda: _assert_equal(selected_count(page, FLAT_GRID) >= 2, True))
    button(page, FLAT_GRID).click()
    wait_marker(page, "event_0", "stSelectionCleared")
    wait_marker(page, "selected_0", "0")
    assert selected_count(page, FLAT_GRID) == 0
    expect(button(page, FLAT_GRID)).to_be_disabled()


def test_clear_reaches_rows_hidden_by_a_filter(page: Page):
    tick(page, FLAT_GRID, "0")  # alpha
    expect(row(page, FLAT_GRID, "0").first).to_have_class(re.compile(r"ag-row-selected"))
    name_filter(page, "bravo")
    # The filter reruns the app (grid 0 subscribes to filterChanged), so
    # Python has seen the hidden row selected before the clear.
    wait_marker(page, "event_0", "filterChanged")
    wait_marker(page, "selected_0", "1")
    eventually(lambda: _assert_equal(
        displayed_rows(page, FLAT_GRID), 1
    ))
    expect(button(page, FLAT_GRID)).to_be_enabled()
    button(page, FLAT_GRID).click()
    wait_marker(page, "event_0", "stSelectionCleared")
    wait_marker(page, "selected_0", "0")
    expect(button(page, FLAT_GRID)).to_be_disabled()
    name_filter(page, "")
    eventually(lambda: _assert_equal(
        displayed_rows(page, FLAT_GRID), 6
    ))
    wait_marker(page, "event_0", "filterChanged")
    time.sleep(SETTLE)
    assert selected_count(page, FLAT_GRID) == 0
    assert marker(page, "selected_0") == "0"


def test_button_disables_when_new_rows_drop_the_selection(page: Page):
    tick(page, FLAT_GRID, "0")
    expect(button(page, FLAT_GRID)).to_be_enabled()
    runs = int(marker(page, "runs"))
    page.get_by_test_id("stWidgetLabel").get_by_text("drop rows").click()
    eventually(lambda: _assert_equal(int(marker(page, "runs")) > runs, True))
    eventually(lambda: _assert_equal(
        displayed_rows(page, FLAT_GRID), 4
    ))
    expect(button(page, FLAT_GRID)).to_be_disabled()
    assert selected_count(page, FLAT_GRID) == 0


def test_one_rerun_per_clear_with_selection_changed_subscribed(page: Page):
    eu = group_row_index(page, GROUPED_GRID, "EU")
    tick(page, GROUPED_GRID, eu)
    wait_marker(page, "selected_1", "3")
    time.sleep(SETTLE)
    runs = int(marker(page, "runs"))
    button(page, GROUPED_GRID).click()
    wait_marker(page, "event_1", "stSelectionCleared")
    time.sleep(SETTLE)
    assert int(marker(page, "runs")) == runs + 1
    assert marker(page, "event_1") == "stSelectionCleared"
    assert marker(page, "selected_1") == "0"
    assert selected_count(page, GROUPED_GRID) == 0


def test_custom_label_and_alignment(page: Page):
    b = button(page, GROUPED_GRID)
    expect(b).to_have_text("Reset")
    right = container(page, GROUPED_GRID).locator(
        ".ag-toolbar .ag-toolbar-right-start ~ * .ag-toolbar-button"
    )
    expect(right).to_have_count(1)
    expect(right).to_have_text("Reset")
    # The default label is used where no label is given.
    expect(button(page, FLAT_GRID)).to_have_text("Clear selection")


def test_no_button_without_row_selection(page: Page):
    """Without row selection the item leaves the toolbar, and a toolbar that
    declared nothing else is not drawn at all — no empty strip above the
    header. A live update adding `rowSelection` brings both back."""
    toolbar = container(page, NO_SELECTION_GRID).locator(".ag-toolbar")
    expect(button(page, NO_SELECTION_GRID)).to_have_count(0)
    expect(toolbar).to_be_hidden()
    expect(page.get_by_test_id("stException")).to_have_count(0)
    runs = int(marker(page, "runs"))
    page.get_by_test_id("stWidgetLabel").get_by_text("select rows").click()
    eventually(lambda: _assert_equal(int(marker(page, "runs")) > runs, True))
    expect(toolbar).to_be_visible()
    expect(button(page, NO_SELECTION_GRID)).to_be_visible()
    expect(button(page, NO_SELECTION_GRID)).to_be_disabled()
    expect(page.get_by_test_id("stException")).to_have_count(0)
