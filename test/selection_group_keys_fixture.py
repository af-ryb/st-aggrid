"""The fixed frame of the selection-group-keys e2e app, and the coverage maths.

Imported by `grid_selection_group_keys.py` (the app) and by the test, so both
read one frame. It imports no Streamlit: importing the app module from a test
would run its Streamlit calls.

Every ticked-group scenario states its expected keys from this frame, so the
shape matters:

  region  country  install_date  bucket  ids
  EU      DE       2026-01-01    A, B    1, 2
  EU      FR       2026-01-02    A, B    3, 4
  US      USA      2026-01-01    A, B    5, 6
  US      CA       2026-01-02    A, B    7, 8
  None    XX       2026-01-01    A, B    9, 10

Every group has two leaves, so a lone leaf never collapses to its group's key
by accident. `region` is NULL for ids 9 and 10. `value` is 100 everywhere but
for id 3 (bucket A, EU / 2026-01-02), which is 1: a pivot filter `A > 50`
hides exactly that leaf group.
"""

import pandas as pd

ROWS = [
    # id, region, country, install_date, bucket, value
    (1, "EU", "DE", "2026-01-01", "A", 100),
    (2, "EU", "DE", "2026-01-01", "B", 100),
    (3, "EU", "FR", "2026-01-02", "A", 1),
    (4, "EU", "FR", "2026-01-02", "B", 100),
    (5, "US", "USA", "2026-01-01", "A", 100),
    (6, "US", "USA", "2026-01-01", "B", 100),
    (7, "US", "CA", "2026-01-02", "A", 100),
    (8, "US", "CA", "2026-01-02", "B", 100),
    (9, None, "XX", "2026-01-01", "A", 100),
    (10, None, "XX", "2026-01-01", "B", 100),
]

COLUMNS = ["id", "region", "country", "install_date", "bucket", "value"]

# Grouping columns, outermost first, per grid index.
GROUPING = {
    0: ["region", "country"],
    1: ["region", "install_date"],
    3: ["region"],
    4: ["region", "country"],
    5: ["region", "country"],
}


def frame() -> pd.DataFrame:
    return pd.DataFrame(ROWS, columns=COLUMNS).astype({"region": object})


def _plain(value):
    return None if value is None or value != value else value


def tuples_of_rows(rows: list[dict], fields: list[str]) -> set[tuple]:
    """The grouping tuples of a list of row dicts (NULL is `None`)."""
    return {tuple(_plain(row.get(f)) for f in fields) for row in rows}


def covered_tuples(keys: list[dict], fields: list[str]) -> set[tuple]:
    """The full-grain grouping tuples of every frame row some key covers.

    A key covers a row when every `field: value` pair of the key equals the
    row's raw value (`None` for NULL).
    """
    covered = set()
    for _id, *rest in ROWS:
        row = dict(zip(COLUMNS[1:], rest))
        if any(all(_plain(row[f]) == v for f, v in key.items()) for key in keys):
            covered.add(tuple(row[f] for f in fields))
    return covered
