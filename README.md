# DealerFlow AI 

An AI agent that helps a car dealership answer customer messages faster: it understands what the customer wants, checks available slots, drafts a reply, and saves every lead. A human approves replies before they are sent.

> Portfolio project by Adham, built with **Claude Code**. 🚧 Work in progress.

## Why
Dealership staff answer WhatsApp and Facebook messages by hand. Replies are slow, leads get lost, and managers have no clear numbers. See the full analysis in [docs/business-analysis.md](docs/business-analysis.md).

## Use case diagram
[![Use Case Diagram](docs/diagrams/use-case.svg)](docs/diagrams/use-case.svg)

*Click the diagram to open it full size.*

| UC ID | Use case | Main actor |
|---|---|---|
| UC-01 | Send Inquiry Message | Customer |
| UC-02 | Process Message | System + Claude API |
| UC-03 | Classify Intent | System |
| UC-04 | Extract Customer Details | System |
| UC-05 | Request Test Drive | Customer |
| UC-06 | Book Service Appointment | Customer |
| UC-07 | Check Available Slots | System |
| UC-08 | Draft Reply | System |
| UC-09 | Approve / Edit Reply | Sales Rep, Service Advisor |
| UC-10 | Escalate Complaint | System → Customer Service |
| UC-11 | Handle Complaint | Customer Service |
| UC-12 | View KPI Dashboard | Branch Manager |
| UC-13 | Manage Slots | Service Advisor |

Each use case is linked to the requirements (FR-01 … FR-10) in [docs/business-analysis.md](docs/business-analysis.md#52-use-cases-and-requirements-traceability).

## Project structure
```
dealerflow-ai/
├── data/          fake customer messages + slots (test data only)
├── docs/          business analysis and diagrams
├── src/           the agent's Python code
├── tests/         accuracy and code checks
├── .env.example   template for settings (copy to .env)
└── requirements.txt
```

## Getting started (Windows)
```powershell
git clone https://github.com/AdhamAwamry/dealerflow-agent.git
cd dealerflow-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python src/database.py                 # build the database with the sample data
python src/agent.py                    # the agent processes all new messages
streamlit run src/approval_app.py      # approval screen: open http://localhost:8501
streamlit run src/dashboard_app.py     # KPI dashboard (in a second terminal: it opens on the next free port)
python -m unittest discover tests -v   # run the automatic tests
```

## Human approval (human-in-the-loop)
Nothing is sent to a customer without a person. On the approval screen each staff member sees only their own queue
(Sales Rep: sales + test drives, Service Advisor: service, Customer Service: complaints, complaints first):

| Action | Result |
|---|---|
| **Approve** | Reply is final; the held booking is **confirmed** |
| **Edit, then approve** | Edited reply is final; the original draft is kept in the action log |
| **Reject** | Nothing is sent; the held slot is **free** again |
| No decision within 2 hours | The hold **expires** and the slot is freed automatically |

Replies are not really sent yet (WhatsApp / Facebook connection is a future step, FR-10).

## How the agent works
```
message → analyze (intent + details) → save lead → check slots → draft reply → wait for human approval
```
| Situation | What the agent does |
|---|---|
| Sales question | Saves the lead, drafts a reply, offers a test drive |
| Test drive / service, slot free | **Holds** the slot for 2 hours and asks the customer to confirm |
| Slot not free | Suggests the **2 nearest free times** |
| Car or day missing | Asks a clarifying question |
| Complaint | **High priority**, escalated to customer service |
| Greeting / spam / unclear | Polite "how can we help?", no lead |
| Error | Message goes to a **manual queue** for staff |

Replies are in English for English messages and in Egyptian Arabic for Arabic, Franco and mixed messages.
### Two brains, one agent
The "brain" understands the message; the rest of the agent (slots, replies, approval, database) is the same for both.

| `USE_MOCK` in `.env` | Brain | Needs |
|---|---|---|
| `true` (default) | `src/mock_brain.py`: keyword rules in English, Arabic and Franco | nothing, free |
| `false` | `src/claude_brain.py`: Claude (`claude-opus-5-5`) with structured outputs | an Anthropic API key with credit |

The Claude brain returns exactly the same fields as the mock brain (intent, brand, models, date, time, name, phone).
Claude only *understands* the message: booking decisions stay in tested Python code, and a human approves every reply.

**To use Claude:** get a key at [console.anthropic.com](https://console.anthropic.com) (API Keys; the API is pay-as-you-go,
separate from a Claude.ai subscription), put it in `.env` as `ANTHROPIC_API_KEY=sk-ant-...` and set `USE_MOCK=false`.
Never commit `.env` (it is in `.gitignore`).

## KPI dashboard (Branch Manager)
`streamlit run src/dashboard_app.py` shows the KPIs from the business analysis, live from the database:

| KPI (target) | Shown as |
|---|---|
| Leads lost without reply (close to 0) | replies sent vs. not answered yet, reply status chart |
| Leads saved in the system (100%) | requests saved as leads |
| Double-bookings (0) | slots with more than one active booking |
| Correct intent classification (> 90%) | step 8 test set result + accuracy per intent with the 90% target line |
| First response time (< 5 min) | average minutes from the agent's draft to the staff decision* |

Plus: messages by intent and channel, slots for the next 14 days (free / held / booked), and the complaints list.
Every chart has hover details and a data table; colours are colour-blind safe in light and dark mode.

\* The sample messages have invented "received" times, so in the demo the dashboard measures draft → decision with real clock times.

## Accuracy (KPI: > 90% correct intent)
Measured on **40 unseen test messages** (`data/test_messages.csv`, committed before the first evaluation).
The 30 sample messages are only a tuning set: the mock rules were written on them, so their 100% is not a real score.

| Brain | Test set intent accuracy | KPI | Details extraction (brand, model, date, time, name, phone) |
|---|---|---|---|
| Mock (keyword rules) | **60%** (24/40) | ❌ FAIL | 98–100% |
| Claude | not measured yet (needs an API key) | – | – |

What the test showed: when a customer uses words the rules don't know ("بكام", "try the Stelvio", "بتسخن"),
the mock brain falls back to *other*. It missed **4 of 7 complaints**, which is the highest business risk.
Details (car, date, phone) are extracted very well once the intent is right.
Full report with the confusion matrix: [docs/accuracy-report.md](docs/accuracy-report.md).
Re-run it with `python src/evaluate.py --report docs/accuracy-report.md`.

## Status
- [x] Project setup (folders, virtual environment, Git)
- [x] Sample data: 30 fake messages (English, Arabic, Franco, mixed) with answer key + 480 slots ([data/](data/README.md))
- [x] Database: SQLite with messages, leads, slots, bookings, action log; double-booking blocked by the database ([design](docs/database.md))
- [x] Business analysis (AS-IS / TO-BE, use cases, requirements, KPIs)
- [x] Agent (mock mode): classify → extract → check slots → draft reply → save, 46 automatic tests
- [x] Claude API integration: built and tested with a fake client (no cost); not yet run with a real API key
- [x] Human approval step: Streamlit screen, approve / edit / reject per role, 2-hour holds
- [x] Accuracy test on unseen messages: mock brain 60% intent (KPI not met), report in `docs/`
- [x] KPI dashboard: Streamlit page with the business analysis KPIs, charts and complaints list
