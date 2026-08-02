"""Optimal-lineup solver.

Assigning players to starting slots is a transversal matroid, so the greedy
algorithm — take players in descending score order, keep one if the enlarged
set still has a perfect matching into the slots — is provably optimal. The
matching test is a standard augmenting-path search (Kuhn's algorithm).
"""

from __future__ import annotations

SLOT_ELIGIBILITY: dict[str, frozenset[str]] = {
    "QB": frozenset({"QB"}),
    "RB": frozenset({"RB"}),
    "WR": frozenset({"WR"}),
    "TE": frozenset({"TE"}),
    "K": frozenset({"K"}),
    "DEF": frozenset({"DEF"}),
    "DL": frozenset({"DL"}),
    "LB": frozenset({"LB"}),
    "DB": frozenset({"DB"}),
    "FLEX": frozenset({"RB", "WR", "TE"}),
    "WRRB_FLEX": frozenset({"WR", "RB"}),
    "REC_FLEX": frozenset({"WR", "TE"}),
    "WRRB_WRT": frozenset({"WR", "RB", "TE"}),
    "SUPER_FLEX": frozenset({"QB", "RB", "WR", "TE"}),
    "IDP_FLEX": frozenset({"DL", "LB", "DB"}),
}

BENCH_SLOTS = frozenset({"BN", "IR", "TAXI"})


def starting_slots(roster_positions: list[str]) -> list[str]:
    """Filter a league's `roster_positions` down to the slots that actually score."""
    return [slot for slot in roster_positions if slot not in BENCH_SLOTS]


def slot_accepts(slot: str, positions: frozenset[str] | set[str]) -> bool:
    eligible = SLOT_ELIGIBILITY.get(slot)
    if eligible is None:
        # Unknown/custom slot — accept anything rather than silently dropping it.
        return True
    return bool(eligible & positions)


def best_lineup(
    slots: list[str],
    candidates: list[tuple[str, float, frozenset[str]]],
) -> tuple[float, dict[int, str]]:
    """Highest-scoring legal lineup from `candidates`.

    `candidates` is a list of (player_id, points, eligible_positions).
    Returns the total and a {slot_index: player_id} assignment. Players with
    negative scores are never forced into a slot.
    """
    if not slots or not candidates:
        return 0.0, {}

    order = sorted(range(len(candidates)), key=lambda i: -candidates[i][1])
    slot_to_player: dict[int, int] = {}

    def try_assign(player_index: int, visited: set[int]) -> bool:
        for slot_index, slot in enumerate(slots):
            if slot_index in visited:
                continue
            if not slot_accepts(slot, candidates[player_index][2]):
                continue
            visited.add(slot_index)
            incumbent = slot_to_player.get(slot_index)
            if incumbent is None or try_assign(incumbent, visited):
                slot_to_player[slot_index] = player_index
                return True
        return False

    for player_index in order:
        if candidates[player_index][1] < 0:
            continue
        try_assign(player_index, set())

    total = sum(candidates[p][1] for p in slot_to_player.values())
    assignment = {slot: candidates[p][0] for slot, p in slot_to_player.items()}
    return round(total, 2), assignment
