# CLAUDE.md — CarService Agent

This file gives Claude Code the context of this project. Read it before every task.

## About the developer
- Adham: MIS graduate, aiming for Business Analyst / Digital Transformation / BI roles.
- Beginner in programming (no computer science background). Learning Claude Code.
- English is intermediate: explain in **simple English, step by step**, like teaching a beginner.
- Before writing code, explain **what** you will do and **why** in 2–4 short sentences.
- After writing code, explain how to run it and what each main part does.
- Build in **small steps**. One feature at a time. Test each step before the next.
- Correct my mistakes honestly. Do not just agree with me.

## What this project is
CarService Agent is a portfolio project: an AI agent for a car dealership.
It reads customer messages, understands the intent (sales inquiry, test drive, service booking, complaint), extracts details, checks available slots, drafts a reply, and saves everything in a database. A human approves replies before they are sent (human-in-the-loop). A dashboard shows KPIs.

Full business analysis: `docs/business-analysis.md` (problem, stakeholders, AS-IS / TO-BE, use case model, requirements FR-01..FR-10, KPIs, scope).
Use case diagram: `docs/diagrams/use-case.svg` (source: `use-case.dot`, render with Graphviz `dot`).

## Tech plan (version 1)
- Language: Python 3.13 on Windows
- Database: SQLite (one file, no server)
- AI: Claude API via the official `anthropic` Python package
- **Mock mode first:** build the agent with a simple rule-based "fake brain" so everything works without an API key. Add the real Claude API later, behind a setting (`USE_MOCK=true/false`).
- UI / dashboard: decide later (Streamlit is a likely choice; Power BI can read the SQLite data)
- Test data: realistic **fake** customer messages in English, Egyptian Arabic, and mixed. No real customer data.

## Rules
- Never commit secrets. API keys go in a `.env` file, which is in `.gitignore`.
- Keep the code simple and well commented. Prefer clarity over clever code.
- Link code to the requirements: mention the FR or UC ID in comments where it helps (for example `# FR-02: classify intent`).
- Make a small Git commit after each working step, with a clear message.
- Update `README.md` when a feature is added.

## Roadmap
1. ✅ Business analysis + use case model
2. ✅ Project setup: folder structure, virtual environment, Git, first commit, push to GitHub (https://github.com/AdhamAwamry/dealerflow-agent)
3. ✅ Sample data: ~30 fake customer messages + slots table (`data/messages.csv`, `data/slots.csv` from `src/generate_slots.py`; brands: Mercedes, Lynk & Co, Jeep, Alfa Romeo; "today" = 2026-12-11)
4. ✅ Database: leads, bookings, messages, action log (+ slots table). `src/database.py`, design in `docs/database.md`, tests: `python -m unittest discover tests -v`
5. ✅ Agent v1 (mock mode): classify → extract → check slots → draft reply → save (`src/mock_brain.py` + `src/agent.py`; 46 tests pass. Mock rules were tuned on the 30 sample messages, so step 8 must use NEW unseen messages)
6. ✅ Human approval step (`src/approval.py` rules + `src/approval_app.py` Streamlit page; run `streamlit run src/approval_app.py`; 60 tests pass)
7. 🟡 Real Claude API replacing mock mode: BUILT (`src/claude_brain.py`, structured outputs instead of tool use: Claude only understands, Python decides bookings; 12 tests with a fake client). NOT yet run live: Adham chose not to pay for API credit now (personal learning project). Do not ask for a key again unless he brings it up.
8. ✅ Test accuracy against labeled messages (KPI: > 90% correct intent). `src/evaluate.py`, unseen test set `data/test_messages.csv` (40). Result: mock brain 60% intent on the test set (FAIL), details 98–100%. Do NOT tune the mock rules on the test set; any rule change needs a new, fresh test set. Claude brain not measured (no API key).
9. ✅ KPI dashboard (`src/kpis.py` + `src/dashboard_app.py`, Streamlit + Altair; palette validated light/dark; run `streamlit run src/dashboard_app.py`)
10. ✅ README, demo video, resume bullet: README rewritten as portfolio front page, `docs/demo-script.md` written, CV/LinkedIn/interview notes in `C:\Claude.A\career-notes.md` (outside the repo on purpose). Still to do by Adham: screenshots in `docs/images/` and recording the video.
