# AI Assistant for an MLM Dashboard

A demo of an in-dashboard assistant that lets a distributor ask plain-language questions
("what do I need for Gold?", "who in my team is inactive?", "why was last month's commission lower?")
and get answers computed from their own data.

Built to show a company like Jamtech Technologies (which builds MLM software) what an AI feature
could look like on top of an existing dashboard. It uses **mock data** and a **demo compensation plan**.

## How it works

```
Browser (static/index.html)
   |  POST /api/chat
FastAPI (app/main.py)
   |
Assistant (app/assistant.py) --- Gemini + tool calling   (if GEMINI_API_KEY is set)
                             \-- keyword router, same tools (offline fallback)
   |
Tools (app/tools.py)  ->  plan calculator (app/plan.py)  ->  data (app/data.py)
```

Design choices worth mentioning in an interview or demo:

- **The AI never does the maths.** Commission, rank and payout numbers come from plain Python
  functions in `plan.py`. The model only picks a tool and explains the result, so numbers can't be hallucinated.
- **Data isolation.** Tools are created per logged-in member (`make_tools(member_id)`), so the assistant
  can only see that member's own data and downline. There is a test for this.
- **Safe wording.** The system prompt forbids income promises or "get rich" language, which matters in
  this industry.
- **Works without an API key.** Offline mode uses the same tools, so the demo never breaks.

## Run it

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# optional: enable Gemini
export GEMINI_API_KEY=your_key   # Windows PowerShell: $env:GEMINI_API_KEY="your_key"
# optional: export GEMINI_MODEL=gemini-2.5-flash

uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000, pick a member in the top-right, and chat.

Run tests: `pytest`

## Demo plan (mock)

| Item | Value |
|---|---|
| Level income | L1 10%, L2 5%, L3 3%, L4 1%, L5 1% of each downline member's monthly PV |
| Ranks | Bronze; Silver 5,000 team PV; Gold 20,000 + 3 directs; Diamond 60,000 + 5 directs |
| Rank bonus | 1% / 2% / 3% of team PV for Silver / Gold / Diamond |
| Minimum payout | Rs 500 (smaller amounts carry forward) |

Edit `app/data.py` to change the plan, or replace its functions with real database queries.

## Ideas to extend

- Replace mock data with a SQL database and real login (JWT/session) instead of the demo member picker.
- Add a "what-if" tool: "if my 3 inactive members each buy 2,000 PV, what is my commission?" (still computed in Python).
- Add Hindi/Hinglish replies and voice input.
- Log every question and tool call for audit.
