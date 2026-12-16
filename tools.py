"""Tools the assistant can call. They are bound to ONE logged-in member,
so the assistant can only ever see that member's own data and downline."""
from __future__ import annotations

from . import plan
from .data import CURRENT_MONTH, MONTHS, children_of, descendants, get_member


def make_tools(member_id: str) -> dict:
    """Return {name: function} bound to member_id. Docstrings double as tool descriptions."""
    me = get_member(member_id)
    assert me is not None

    def get_my_summary() -> dict:
        """Get the member's overview: rank, direct recruits, team size, personal and team sales volume (PV) and this month's commission."""
        b = plan.commission_breakdown(member_id, CURRENT_MONTH)
        return {
            "name": me.name, "member_id": me.id, "joined": me.joined,
            "month": CURRENT_MONTH, "rank": b["rank"],
            "direct_recruits": len(children_of(member_id)),
            "team_size": len(descendants(member_id)),
            "personal_pv": me.monthly_pv[CURRENT_MONTH],
            "team_pv": plan.team_pv(member_id, CURRENT_MONTH),
            "commission_this_month_inr": b["total"],
        }

    def get_my_downline(max_depth: int = 1) -> list:
        """List downline members with depth, join month and this month's PV. max_depth 1 = direct recruits only, up to 5."""
        depth_cap = max(1, min(int(max_depth), 5))
        return [
            {"id": m.id, "name": m.name, "depth": d, "joined": m.joined,
             "pv_this_month": m.monthly_pv[CURRENT_MONTH]}
            for m, d in descendants(member_id, depth_cap)
        ]

    def get_commission_breakdown(month: str = CURRENT_MONTH) -> dict:
        """Commission for a month (format YYYY-MM, available: 2026-10, 2026-11, 2026-12), split into level income, rank bonus and total, in INR."""
        if month not in MONTHS:
            return {"error": f"No data for {month}. Available months: {MONTHS}"}
        return plan.commission_breakdown(member_id, month)

    def get_rank_progress() -> dict:
        """Show the current rank and exactly what is still needed (team PV and direct recruits) to reach the next rank."""
        return plan.rank_progress(member_id)

    def get_top_performers(limit: int = 5) -> list:
        """Top downline members by PV this month."""
        rows = [(m, d) for m, d in descendants(member_id) if m.monthly_pv[CURRENT_MONTH] > 0]
        rows.sort(key=lambda r: r[0].monthly_pv[CURRENT_MONTH], reverse=True)
        return [{"id": m.id, "name": m.name, "depth": d, "pv_this_month": m.monthly_pv[CURRENT_MONTH]}
                for m, d in rows[: max(1, min(int(limit), 20))]]

    def get_inactive_members() -> list:
        """Downline members with zero PV this month (candidates for a follow-up)."""
        return [{"id": m.id, "name": m.name, "depth": d,
                 "last_month_pv": m.monthly_pv[MONTHS[-2]]}
                for m, d in descendants(member_id) if m.monthly_pv[CURRENT_MONTH] == 0]

    def get_payout_history() -> list:
        """Monthly earnings and payout status (paid, carried forward, or month still open)."""
        return plan.payout_history(member_id)

    def explain_plan() -> dict:
        """Explain the compensation plan: level rates, rank requirements, rank bonuses and minimum payout."""
        return plan.plan_description()

    fns = [get_my_summary, get_my_downline, get_commission_breakdown, get_rank_progress,
           get_top_performers, get_inactive_members, get_payout_history, explain_plan]
    return {f.__name__: f for f in fns}
