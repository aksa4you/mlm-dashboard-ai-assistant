"""The assistant: Gemini with tool-calling when GEMINI_API_KEY is set,
otherwise a simple keyword router that calls the same tools (works offline)."""
from __future__ import annotations

import os
import re

from .data import CURRENT_MONTH, MONTHS
from .tools import make_tools

SYSTEM_PROMPT = """You are the assistant inside an MLM distributor dashboard.
Rules:
- Answer ONLY from tool results. Never invent members, numbers, ranks or dates.
- Call a tool for every factual question; do not do commission maths yourself.
- Amounts are in Indian rupees (Rs). PV = sales volume points.
- Never promise or estimate future income, and never encourage recruiting by
  suggesting people will get rich. Describe only what the data shows.
- You can only see the logged-in member's own data and their downline.
- Keep answers short (under 120 words), plain language, bullets for lists.
- If asked something outside the dashboard data, say you can't help with that here."""

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def answer(member_id: str, message: str, history: list[dict] | None = None) -> dict:
    history = history or []
    if os.environ.get("GEMINI_API_KEY"):
        try:
            return {"reply": _gemini_reply(member_id, message, history), "mode": "gemini"}
        except Exception as exc:  # network, quota, bad model name...
            reply = _offline_reply(member_id, message)
            return {"reply": reply, "mode": "offline",
                    "warning": f"Gemini failed ({type(exc).__name__}); used offline mode."}
    return {"reply": _offline_reply(member_id, message), "mode": "offline"}


# --------------------------------------------------------------------- Gemini
def _gemini_reply(member_id: str, message: str, history: list[dict]) -> str:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    tools = list(make_tools(member_id).values())  # python functions -> auto function calling

    contents = [
        types.Content(
            role="user" if h.get("role") == "user" else "model",
            parts=[types.Part(text=str(h.get("text", "")))],
        )
        for h in history[-8:]
    ]
    contents.append(types.Content(role="user", parts=[types.Part(text=message)]))

    resp = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT, tools=tools, temperature=0.2
        ),
    )
    return (resp.text or "").strip() or "Sorry, I couldn't produce an answer."


# -------------------------------------------------------------------- Offline
_MONTH_WORDS = {"october": "2026-10", "november": "2026-11", "december": "2026-12"}


def _detect_month(text: str) -> str:
    t = text.lower()
    m = re.search(r"20\d\d-\d\d", t)
    if m and m.group(0) in MONTHS:
        return m.group(0)
    for word, val in _MONTH_WORDS.items():
        if word in t:
            return val
    if "last month" in t or "previous month" in t:
        return MONTHS[-2]
    return CURRENT_MONTH


def _inr(x: float) -> str:
    return f"Rs {x:,.0f}"


def _offline_reply(member_id: str, message: str) -> str:
    t = message.lower()
    tools = make_tools(member_id)

    if any(k in t for k in ("rank", "next level", "promot", "reach gold", "reach silver", "diamond")):
        p = tools["get_rank_progress"]()
        if not p.get("next_rank"):
            return f"You're at {p['current_rank']}, the highest rank."
        return (
            f"You're **{p['current_rank']}**. For **{p['next_rank']}** you need "
            f"{_inr(p['needs_team_pv'])} team PV this month (you have {_inr(p['team_pv'])}; "
            f"gap {_inr(p['team_pv_gap'])}) and {p['needs_directs']} direct recruits "
            f"(you have {p['directs']}; gap {p['directs_gap']})."
        )

    if any(k in t for k in ("inactive", "not active", "no sales", "zero", "follow up", "follow-up")):
        rows = tools["get_inactive_members"]()
        if not rows:
            return "Everyone in your downline has sales this month."
        lines = [f"- {r['name']} ({r['id']}, level {r['depth']}) - last month {_inr(r['last_month_pv'])} PV"
                 for r in rows]
        return f"{len(rows)} downline members have no PV this month:\n" + "\n".join(lines)

    if any(k in t for k in ("top", "best", "highest")):
        rows = tools["get_top_performers"](5)
        lines = [f"- {r['name']} ({r['id']}, level {r['depth']}): {_inr(r['pv_this_month'])} PV" for r in rows]
        return "Top performers this month:\n" + "\n".join(lines)

    if any(k in t for k in ("payout", "withdraw", "paid", "carried", "wallet")):
        rows = tools["get_payout_history"]()
        lines = [f"- {r['month']}: earned {_inr(r['earned'])} - {r['status']}" for r in rows]
        return "Payout history:\n" + "\n".join(lines)

    if any(k in t for k in ("plan", "how does", "how do", "rules", "rates", "explain", "work")):
        p = tools["explain_plan"]()
        lv = ", ".join(f"L{k.split('_')[1]} {v}%" for k, v in p["level_rates_pct"].items())
        rk = "; ".join(f"{r['rank']}: {_inr(r['min_team_pv_in_month'])} team PV + "
                       f"{r['min_direct_recruits']} directs -> {r['rank_bonus_pct_of_team_pv']}% bonus"
                       for r in p["ranks"])
        return (f"Level income (% of each downline member's monthly PV): {lv}.\n"
                f"Ranks: {rk}.\nMinimum payout: {_inr(p['minimum_payout_inr'])} "
                f"(smaller amounts roll over).")

    if any(k in t for k in ("commission", "earn", "income", "bonus", "made")):
        month = _detect_month(t)
        b = tools["get_commission_breakdown"](month)
        if "error" in b:
            return b["error"]
        lv = "\n".join(f"- Level {x['level']} ({x['rate_pct']}%): {_inr(x['amount'])} on {_inr(x['volume'])} PV"
                       for x in b["levels"] if x["volume"])
        return (f"**{b['month']}** - total {_inr(b['total'])} (rank {b['rank']}).\n{lv}\n"
                f"- Rank bonus: {_inr(b['rank_bonus'])}")

    if any(k in t for k in ("downline", "team", "direct", "recruit", "who")):
        deep = "all" in t or "level" in t or "team" in t
        rows = tools["get_my_downline"](5 if deep else 1)
        lines = [f"- {r['name']} ({r['id']}, level {r['depth']}) - {_inr(r['pv_this_month'])} PV"
                 for r in rows[:15]]
        more = f"\n...and {len(rows) - 15} more." if len(rows) > 15 else ""
        return f"{len(rows)} members:\n" + "\n".join(lines) + more

    s = tools["get_my_summary"]()
    return (
        f"Hi {s['name'].split()[0]}! You're **{s['rank']}** with {s['direct_recruits']} direct recruits and a "
        f"team of {s['team_size']}. This month: {_inr(s['personal_pv'])} personal PV, "
        f"{_inr(s['team_pv'])} team PV, {_inr(s['commission_this_month_inr'])} commission.\n"
        "Try: 'what's needed for my next rank?', 'who is inactive?', 'last month commission', 'explain the plan'."
    )
