"""Mock MLM network data (deterministic, seeded).

Swap this module for real database queries when connecting to a real system.
All money values are in INR, and 1 PV (point value) = Rs 1 of sales volume.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

MONTHS = ["2026-10", "2026-11", "2026-12"]
CURRENT_MONTH = MONTHS[-1]

# Compensation plan (demo values)
LEVEL_RATES = {1: 0.10, 2: 0.05, 3: 0.03, 4: 0.01, 5: 0.01}  # % of downline PV by depth
MAX_DEPTH = max(LEVEL_RATES)
MIN_PAYOUT = 500  # below this, the amount is carried forward

# (name, min team PV in the month, min direct recruits, rank bonus rate on team PV)
RANKS = [
    ("Bronze", 0, 0, 0.00),
    ("Silver", 5_000, 0, 0.01),
    ("Gold", 20_000, 3, 0.02),
    ("Diamond", 60_000, 5, 0.03),
]

NAMES = [
    "Riya Sharma", "Arjun Verma", "Neha Gupta", "Karan Singh", "Pooja Mishra",
    "Amit Yadav", "Sana Khan", "Rahul Tiwari", "Anjali Pandey", "Vikas Srivastava",
    "Zoya Ansari", "Manish Dubey", "Kavita Joshi", "Rohit Chauhan", "Isha Agarwal",
    "Deepak Rawat", "Mehak Siddiqui", "Sandeep Maurya", "Nidhi Saxena", "Faizan Ali",
    "Shreya Bajpai", "Gaurav Kapoor", "Tanvi Rastogi", "Harsh Vardhan", "Ayesha Rizvi",
    "Pankaj Shukla", "Divya Nair", "Sumit Kushwaha", "Rekha Patel", "Imran Qureshi",
    "Bhavna Trivedi", "Ashish Tandon", "Sakshi Awasthi", "Naveen Reddy", "Komal Jaiswal",
    "Yash Chaturvedi", "Lubna Hashmi", "Ritesh Mehra", "Simran Kaur", "Tarun Bhatia",
    "Alisha Fatima", "Mohit Dixit", "Preeti Sinha", "Danish Raza", "Garima Bhardwaj",
]


@dataclass(frozen=True)
class Member:
    id: str
    name: str
    sponsor_id: str | None
    joined: str  # YYYY-MM
    monthly_pv: dict[str, int]


def _build() -> dict[str, Member]:
    rng = random.Random(42)
    members: dict[str, Member] = {}
    direct_count: dict[str, int] = {}
    ids: list[str] = []

    for i, name in enumerate(NAMES, start=1):
        mid = f"M{i:03d}"
        if i == 1:
            sponsor, joined = None, "2026-01"
        else:
            # earlier members are likelier sponsors; max 5 directs each
            pool = [m for m in ids if direct_count[m] < 5]
            weights = [1.0 / (1 + ids.index(m)) ** 0.5 for m in pool]
            sponsor = rng.choices(pool, weights=weights, k=1)[0]
            direct_count[sponsor] += 1
            joined = MONTHS[min(len(MONTHS) - 1, (i * len(MONTHS)) // len(NAMES))]
            if i < 15:
                joined = rng.choice(["2026-03", "2026-05", "2026-08", "2026-09"])
        direct_count[mid] = 0
        ids.append(mid)

        pv: dict[str, int] = {}
        for m in MONTHS:
            if m < joined:
                pv[m] = 0
            elif m == CURRENT_MONTH and rng.random() < 0.22:
                pv[m] = 0  # inactive this month
            else:
                pv[m] = rng.randrange(500, 9000, 100)
        members[mid] = Member(mid, name, sponsor, joined, pv)
    return members


MEMBERS: dict[str, Member] = _build()

_CHILDREN: dict[str, list[str]] = {}
for _m in MEMBERS.values():
    if _m.sponsor_id:
        _CHILDREN.setdefault(_m.sponsor_id, []).append(_m.id)


def get_member(member_id: str) -> Member | None:
    return MEMBERS.get(member_id.upper())


def children_of(member_id: str) -> list[str]:
    return _CHILDREN.get(member_id, [])


def descendants(member_id: str, max_depth: int = MAX_DEPTH) -> list[tuple[Member, int]]:
    """Breadth-first list of (member, depth) below member_id, depth starting at 1."""
    out: list[tuple[Member, int]] = []
    frontier = [(c, 1) for c in children_of(member_id)]
    while frontier:
        cid, depth = frontier.pop(0)
        if depth > max_depth:
            continue
        out.append((MEMBERS[cid], depth))
        frontier.extend((c, depth + 1) for c in children_of(cid))
    return out
