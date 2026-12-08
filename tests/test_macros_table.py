def test_table_rows_per_step(macro):
    stats = {
        "laag|1000": {"n": 6, "mean": 80.0, "m2": 10.0},
        "laag|800": {"n": 2, "mean": 83.456, "m2": 2.0},
        "hoog|800": {"n": 9, "mean": 99.0, "m2": 1.0},
    }
    rows = macro("oq_table", stats, "laag", [500, 800, 1000], 1000)
    assert rows == [
        {"flow": 500, "n": 0, "mean": None, "se": None, "delta": None},
        {"flow": 800, "n": 2, "mean": 83.46, "se": 1.0, "delta": 3.46},
        {"flow": 1000, "n": 6, "mean": 80.0, "se": 0.58, "delta": 0.0},
    ]


def test_table_without_baseline_data_has_no_delta(macro):
    stats = {"laag|800": {"n": 1, "mean": 70.0, "m2": 0.0}}
    rows = macro("oq_table", stats, "laag", [800, 1000], 1000)
    assert rows[0] == {"flow": 800, "n": 1, "mean": 70.0, "se": None, "delta": None}
