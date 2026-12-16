import os

os.environ.pop("GEMINI_API_KEY", None)  # tests run in offline mode

from app import plan
from app.assistant import answer
from app.data import CURRENT_MONTH, MEMBERS, descendants
from app.tools import make_tools

ROOT = "M001"


def test_tree_is_consistent():
    for m in MEMBERS.values():
        if m.sponsor_id:
            assert m.sponsor_id in MEMBERS
    assert len(descendants(ROOT)) > 10


def test_commission_total_matches_parts():
    b = plan.commission_breakdown(ROOT, CURRENT_MONTH)
    assert abs(b["total"] - (b["level_income"] + b["rank_bonus"])) < 0.02
    assert abs(b["level_income"] - sum(x["amount"] for x in b["levels"])) < 0.05


def test_level_one_rate_is_ten_percent():
    b = plan.commission_breakdown(ROOT, CURRENT_MONTH)
    lvl1 = next(x for x in b["levels"] if x["level"] == 1)
    assert abs(lvl1["amount"] - lvl1["volume"] * 0.10) < 0.01


def test_tools_cannot_see_outside_downline():
    leaf = next(m.id for m in MEMBERS.values() if not descendants(m.id))
    assert make_tools(leaf)["get_my_downline"](5) == []
    ids = {r["id"] for r in make_tools("M002")["get_my_downline"](5)}
    assert ROOT not in ids


def test_offline_assistant_answers():
    for q in ["what do I need for my next rank", "who is inactive", "last month commission",
              "top performers", "explain the plan", "payout history", "hello"]:
        out = answer(ROOT, q)
        assert out["mode"] == "offline" and out["reply"].strip()


def test_unknown_month_is_handled():
    assert "error" in make_tools(ROOT)["get_commission_breakdown"]("2020-01")
