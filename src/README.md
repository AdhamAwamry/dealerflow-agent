# src/

The Python code of the DealerFlow AI agent.

| File | What it does | Run it |
|---|---|---|
| `generate_slots.py` | builds `data/slots.csv` (step 3) | `python src/generate_slots.py` |
| `database.py` | creates the SQLite database and loads the sample data (step 4) | `python src/database.py` |
| `mock_brain.py` | rule-based "fake AI": finds intent, car, date, time, name, phone (step 5a) | used by `agent.py` |
| `agent.py` | the agent: analyze → lead → slots → draft reply → save (step 5b) | `python src/agent.py` |
| `claude_brain.py` | real AI brain: Claude with structured outputs, same fields as the mock (step 7) | used by `agent.py` when `USE_MOCK=false` |
| `evaluate.py` | accuracy test: brain vs answer key, confusion matrix, Markdown report (step 8) | `python src/evaluate.py --report docs/accuracy-report.md` |
| `kpis.py` | KPI calculations from the database (step 9) | used by `dashboard_app.py` |
| `dashboard_app.py` | KPI dashboard for the Branch Manager (step 9) | `streamlit run src/dashboard_app.py` |
| `approval.py` | approval rules: approve / edit / reject, expire 2-hour holds (step 6a) | used by `approval_app.py` |
| `approval_app.py` | approval web page for staff (step 6b) | `streamlit run src/approval_app.py` |

The brain is chosen with the `USE_MOCK` setting in `.env`:
`true` = `mock_brain.py` (default), `false` = `claude_brain.py` (needs `ANTHROPIC_API_KEY` in `.env`).
Both brains return the same dictionary, so `agent.py` does not change.
