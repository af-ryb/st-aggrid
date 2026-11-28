"""Unit tests for the clear-selection toolbar item's Python side."""

import warnings

import pytest

from st_aggrid.aggrid import _warn_if_clear_selection_without_enterprise
from st_aggrid.clear_selection import (
    CLEAR_SELECTION_TOOLBAR_ITEM,
    declares_clear_selection,
)

ITEM = "stClearSelectionToolbarItem"


def test_the_constant_is_the_literal_the_frontend_registers_under():
    assert CLEAR_SELECTION_TOOLBAR_ITEM == ITEM


@pytest.mark.parametrize(
    "toolbar",
    [
        {"items": [ITEM]},
        {"items": ["separator", ITEM]},
        {"items": [{"toolbarItem": ITEM, "alignment": "right"}]},
    ],
)
def test_declares_clear_selection_true(toolbar):
    assert declares_clear_selection(toolbar) is True


@pytest.mark.parametrize(
    "toolbar",
    [
        None,
        {},
        {"items": ["agFindToolbarItem"]},
        {"items": ITEM},
        {"items": [{"toolbarItem": "agFindToolbarItem"}]},
        ITEM,
    ],
)
def test_declares_clear_selection_false(toolbar):
    assert declares_clear_selection(toolbar) is False


def test_warns_for_the_toolbar_param():
    with pytest.warns(UserWarning, match="stClearSelectionToolbarItem"):
        _warn_if_clear_selection_without_enterprise({"items": [ITEM]}, None, False)


def test_warns_for_grid_options_toolbar():
    with pytest.warns(UserWarning, match="stClearSelectionToolbarItem"):
        _warn_if_clear_selection_without_enterprise(
            None, {"toolbar": {"items": [ITEM]}}, False
        )


def test_warns_for_an_object_item():
    with pytest.warns(UserWarning, match="stClearSelectionToolbarItem"):
        _warn_if_clear_selection_without_enterprise(
            {"items": [{"toolbarItem": ITEM, "alignment": "right"}]}, None, False
        )


@pytest.mark.parametrize("enterprise", [True, "enterprise+AgCharts"])
def test_no_warning_with_enterprise(enterprise):
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _warn_if_clear_selection_without_enterprise(
            {"items": [ITEM]}, None, enterprise
        )


def test_no_warning_without_the_item():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        _warn_if_clear_selection_without_enterprise(
            {"items": ["agFindToolbarItem"]}, {"toolbar": {}}, False
        )
