from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import plan
from .assistant import answer
from .data import CURRENT_MONTH, MEMBERS, MONTHS, children_of, descendants, get_member

STATIC = Path(__file__).resolve().parent.parent / "static"

app = FastAPI(title="MLM Dashboard AI Assistant")


def _member_or_404(member_id: str):
    m = get_member(member_id)
    if not m:
        raise HTTPException(404, f"Unknown member {member_id}")
    return m


@app.get("/api/members")
def list_members():
    """Demo 'login' list. Real apps would use authentication instead."""
    return [{"id": m.id, "name": m.name, "team_size": len(descendants(m.id))}
            for m in MEMBERS.values() if children_of(m.id)]


@app.get("/api/dashboard/{member_id}")
def dashboard(member_id: str):
    m = _member_or_404(member_id)
    b = plan.commission_breakdown(m.id, CURRENT_MONTH)
    return {
        "member": {"id": m.id, "name": m.name, "joined": m.joined},
        "month": CURRENT_MONTH,
        "rank": b["rank"],
        "direct_recruits": len(children_of(m.id)),
        "team_size": len(descendants(m.id)),
        "personal_pv": m.monthly_pv[CURRENT_MONTH],
        "team_pv": plan.team_pv(m.id, CURRENT_MONTH),
        "commission_this_month": b["total"],
        "commission_history": [
            {"month": mo, "total": plan.commission_breakdown(m.id, mo)["total"]} for mo in MONTHS
        ],
        "rank_progress": plan.rank_progress(m.id),
        "downline": [
            {"id": d.id, "name": d.name, "depth": depth, "pv": d.monthly_pv[CURRENT_MONTH]}
            for d, depth in descendants(m.id, 2)
        ],
    }


class ChatIn(BaseModel):
    member_id: str
    message: str = Field(min_length=1, max_length=1000)
    history: list[dict] = Field(default_factory=list)


@app.post("/api/chat")
def chat(body: ChatIn):
    m = _member_or_404(body.member_id)
    return answer(m.id, body.message, body.history)


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
