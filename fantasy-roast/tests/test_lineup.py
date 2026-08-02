from sleeper_roast.lineup import best_lineup, slot_accepts, starting_slots


def candidate(player_id: str, points: float, *positions: str):
    return (player_id, points, frozenset(positions))


def test_starting_slots_drops_bench_and_ir():
    assert starting_slots(["QB", "RB", "FLEX", "BN", "BN", "IR", "TAXI"]) == ["QB", "RB", "FLEX"]


def test_flex_eligibility():
    assert slot_accepts("FLEX", {"RB"})
    assert slot_accepts("FLEX", {"TE"})
    assert not slot_accepts("FLEX", {"QB"})
    assert slot_accepts("SUPER_FLEX", {"QB"})
    assert not slot_accepts("K", {"WR"})


def test_unknown_slot_accepts_anything():
    # Custom league slots shouldn't silently drop players from the optimal lineup.
    assert slot_accepts("SOME_CUSTOM_SLOT", {"WR"})


def test_greedy_reassigns_an_incumbent_to_free_a_slot():
    """The top scorer lands in FLEX first; adding an RB must push it over to WR."""
    total, assignment = best_lineup(
        ["FLEX", "WR"],
        [candidate("wr1", 30, "WR"), candidate("rb1", 20, "RB")],
    )
    assert total == 50.0
    assert assignment[0] == "rb1"  # FLEX
    assert assignment[1] == "wr1"  # WR


def test_picks_the_highest_scoring_legal_combination():
    total, _ = best_lineup(
        ["RB", "FLEX"],
        [
            candidate("rb1", 20, "RB"),
            candidate("wr1", 18, "WR"),
            candidate("te1", 5, "TE"),
            candidate("rb2", 3, "RB"),
        ],
    )
    assert total == 38.0


def test_position_locked_slots_are_respected():
    total, assignment = best_lineup(
        ["QB", "K"],
        [candidate("wr1", 99, "WR"), candidate("qb1", 10, "QB"), candidate("k1", 4, "K")],
    )
    assert total == 14.0
    assert set(assignment.values()) == {"qb1", "k1"}


def test_negative_scores_are_never_forced_into_a_slot():
    total, assignment = best_lineup(
        ["DEF", "K"],
        [candidate("def1", -3, "DEF"), candidate("k1", 6, "K")],
    )
    assert total == 6.0
    assert "def1" not in assignment.values()


def test_empty_inputs():
    assert best_lineup([], [candidate("x", 5, "RB")]) == (0.0, {})
    assert best_lineup(["QB"], []) == (0.0, {})
