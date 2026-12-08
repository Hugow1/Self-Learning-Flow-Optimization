STEPS = [500, 800, 1000]
SCORE = {"cop": 6.0, "cop_ref": 7.95, "score": 75.4}
NO_FLAGS = {}


def st(n, mean, m2):
    return {"n": n, "mean": mean, "m2": m2}


# --- validity -------------------------------------------------------------

def test_invalid_order(macro):
    flags = {"herstart": True, "lowflow": True}
    assert macro("oq_invalid_reason", SCORE, 0.9, 800, 800, flags) == "herstart"


def test_invalid_flag_order_after_restart(macro):
    flags = {"comfort": True, "koelen": True, "setpoint_gewijzigd": True}
    assert macro("oq_invalid_reason", SCORE, 0.9, 800, 800, flags) == "koelen"


def test_invalid_no_score(macro):
    assert macro("oq_invalid_reason", None, 0.9, 800, 800, NO_FLAGS) == "te_weinig_energie"


def test_invalid_short_run(macro):
    assert macro("oq_invalid_reason", SCORE, 0.69, 800, 800, NO_FLAGS) == "te_kort_gedraaid"


def test_invalid_flow_deviation(macro):
    assert macro("oq_invalid_reason", SCORE, 0.9, 780, 650, NO_FLAGS) == "flow_afwijking"


def test_valid_block(macro):
    assert macro("oq_invalid_reason", SCORE, 0.7, 740, 650, NO_FLAGS) == ""


# --- winner ---------------------------------------------------------------

def test_winner_baseline_without_data(macro):
    assert macro("oq_winner", {}, "laag", STEPS, 1000, 6) == 1000


def test_winner_candidate_significant(macro):
    stats = {"laag|1000": st(6, 80, 10), "laag|800": st(6, 83, 10)}
    assert macro("oq_winner", stats, "laag", STEPS, 1000, 6) == 800


def test_winner_not_significant(macro):
    stats = {"laag|1000": st(6, 80, 10), "laag|800": st(6, 81, 10)}
    assert macro("oq_winner", stats, "laag", STEPS, 1000, 6) == 1000


def test_winner_needs_min_blocks(macro):
    stats = {"laag|1000": st(6, 80, 10), "laag|800": st(5, 90, 10)}
    assert macro("oq_winner", stats, "laag", STEPS, 1000, 6) == 1000


def test_winner_highest_mean_of_two(macro):
    stats = {
        "laag|1000": st(6, 80, 10),
        "laag|800": st(6, 83, 10),
        "laag|500": st(6, 85, 10),
    }
    assert macro("oq_winner", stats, "laag", STEPS, 1000, 6) == 500


def test_winner_is_per_class(macro):
    stats = {"hoog|1000": st(6, 80, 10), "hoog|800": st(6, 83, 10)}
    assert macro("oq_winner", stats, "laag", STEPS, 1000, 6) == 1000


# --- class complete -------------------------------------------------------

def test_class_complete(macro):
    full = {f"laag|{f}": st(6, 80, 1) for f in STEPS}
    assert macro("oq_class_complete", full, "laag", STEPS, 6) is True
    partial = dict(full, **{"laag|500": st(5, 80, 1)})
    assert macro("oq_class_complete", partial, "laag", STEPS, 6) is False


# --- next flow ------------------------------------------------------------

NOW = 1_800_000_000


def nxt(macro, stats=None, mode="Leren", counter=1, skip=None, rnd=0):
    return macro(
        "oq_next_flow", stats or {}, "laag", STEPS, 1000, 6, mode, counter, skip or {}, NOW, rnd
    )


def test_next_flow_lowest_n_tiebreak_uses_rnd(macro):
    assert nxt(macro, rnd=0) == 500
    assert nxt(macro, rnd=4) == 800
    stats = {"laag|500": st(1, 80, 0)}
    assert nxt(macro, stats=stats, rnd=0) == 800


def test_next_flow_respects_skip_until(macro):
    skip = {"500": NOW + 100, "800": NOW - 1}
    assert nxt(macro, skip=skip, rnd=0) == 800


def test_next_flow_skips_and_falls_back_to_baseline(macro):
    skip = {str(f): NOW + 100 for f in STEPS}
    assert nxt(macro, skip=skip) == 1000


def test_next_flow_complete_class_explores_every_4th(macro):
    stats = {
        "laag|1000": st(6, 80, 10),
        "laag|800": st(7, 83, 10),
        "laag|500": st(7, 70, 10),
    }
    assert nxt(macro, stats=stats, counter=4) == 1000  # explore: lowest n
    assert nxt(macro, stats=stats, counter=5) == 800


def test_next_flow_modes_uit_and_winner(macro):
    stats = {"laag|1000": st(6, 80, 10), "laag|800": st(6, 83, 10)}
    assert nxt(macro, stats=stats, mode="Uit") == 1000
    assert nxt(macro, stats=stats, mode="Winnaar toepassen") == 800


def test_invalid_dry_run_block_even_when_flow_matches(macro):
    # live finding 2026-12-08: a 950 L/h dry-run block measured 954 L/h at setpoint 1000
    flags = {"proefstand": True}
    assert macro("oq_invalid_reason", SCORE, 0.9, 954, 950, flags) == "proefstand"


def test_invalid_restart_before_dry_run(macro):
    flags = {"proefstand": True, "herstart": True}
    assert macro("oq_invalid_reason", SCORE, 0.9, 954, 950, flags) == "herstart"
