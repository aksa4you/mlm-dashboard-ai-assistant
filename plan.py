"""Compensation-plan calculations (pure functions, no AI involved).

The assistant never does maths itself: it calls these functions via tools,
so every number it reports is computed deterministically.
"""
from __future__ import annotations

from .data import (
    CURRENT_MONTH,
    LEVEL_RATES,
    MAX_DEPTH,
    MIN_PAYOUT,
    MONTHS,
    RANKS,
    children_of,
    descendants,
    get_member,
)


def team_pv(member_id: str, month: str) -> int:
    return sum(m.monthly_pv.get(month, 0) for m, _ in descendants(member_id, MAX_DEPTH))


def rank_for(member_id: str, month: str = CURRENT_MONTH) -> str:
    tpv = team_pv(member_id, month)
    directs = len(children_of(member_id))
    current = RANKS[0][0]
    for name, min_pv, min_directs, _ in RANKS:
        if tpv >= min_pv and directs >= min_directs:
            current = name
    return current


def rank_bonus_rate(rank: str) -> float:
    return next(rate for name, _, _, rate in RANKS if name == rank)


def commission_breakdown(member_id: str, month: str) -> dict:
    by_level: dict[int, dict] = {
        d: {"level": d, "rate_pct": round(r * 100, 1), "volume": 0, "amount": 0.0}
        for d, r in LEVEL_RATES.items()
    }
    for m, depth in descendants(member_id, MAX_DEPTH):
        pv = m.monthly_pv.get(month, 0)
        by_level[depth]["volume"] += pv
        by_level[depth]["amount"] += pv * LEVEL_RATES[depth]
    level_total = sum(v["amount"] for v in by_level.values())

    rank = rank_for(member_id, month)
    tpv = team_pv(member_id, month)
    rank_bonus = tpv * rank_bonus_rate(rank)
    total = level_total + rank_bonus
    return {
        "month": month,
        "rank": rank,
        "levels": [
            {**v, "amount": round(v["amount"], 2)} for v in by_level.values()
        ],
        "level_income": round(level_total, 2),
        "rank_bonus": round(rank_bonus, 2),
        "total": round(total, 2),
    }


def rank_progress(member_id: str) -> dict:
    tpv = team_pv(member_id, CURRENT_MONTH)
    directs = len(children_of(member_id))
    current = rank_for(member_id)
    idx = [r[0] for r in RANKS].index(current)
    if idx == len(RANKS) - 1:
        return {
            "current_rank": current,
            "next_rank": None,
            "team_pv": tpv,
            "directs": directs,
            "message": "Already at the highest rank.",
        }
    name, min_pv, min_directs, rate = RANKS[idx + 1]
    return {
        "current_rank": current,
        "next_rank": name,
        "team_pv": tpv,
        "directs": directs,
        "needs_team_pv": min_pv,
        "needs_directs": min_directs,
        "team_pv_gap": max(0, min_pv - tpv),
        "directs_gap": max(0, min_directs - directs),
        "next_rank_bonus_pct": round(rate * 100, 1),
    }


def payout_history(member_id: str) -> list[dict]:
    """Months before the current one are closed: paid if >= minimum, else carried forward."""
    rows, carried = [], 0.0
    for month in MONTHS:
        earned = commission_breakdown(member_id, month)["total"]
        if month == CURRENT_MONTH:
            rows.append({"month": month, "earned": earned, "carried_in": round(carried, 2),
                         "status": "month open (not yet paid)"})
            continue
        payable = earned + carried
        if payable >= MIN_PAYOUT:
            rows.append({"month": month, "earned": earned, "carried_in": round(carried, 2),
                         "paid": round(payable, 2), "status": "paid"})
            carried = 0.0
        else:
            rows.append({"month": month, "earned": earned, "carried_in": round(carried, 2),
                         "status": f"carried forward (below Rs {MIN_PAYOUT} minimum)"})
            carried = payable
    return rows


def plan_description() -> dict:
    return {
        "level_rates_pct": {f"level_{d}": round(r * 100, 1) for d, r in LEVEL_RATES.items()},
        "ranks": [
            {"rank": n, "min_team_pv_in_month": pv, "min_direct_recruits": d,
             "rank_bonus_pct_of_team_pv": round(b * 100, 1)}
            for n, pv, d, b in RANKS
        ],
        "minimum_payout_inr": MIN_PAYOUT,
        "notes": "Level income = % of each downline member's monthly PV by depth (1-5). "
                 "Rank bonus = rank % x total team PV (levels 1-5). Demo plan, not a real one.",
    }


def exists(member_id: str) -> bool:
    return get_member(member_id) is not None
