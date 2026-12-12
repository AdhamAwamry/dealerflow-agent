# CarService Agent

**An AI agent that answers car-dealership customer messages in English, Egyptian Arabic and Franco: it understands the request, checks free test-drive and service slots, drafts a reply, and saves every lead. A human approves every reply before it is sent.**

> Portfolio project by **Adham** (MIS graduate): from business analysis to a working, tested prototype, built with **Claude Code**.
> All data is fake demo data. Dealership brands: Mercedes, Lynk & Co, Jeep, Alfa Romeo.

| | |
|---|---|
| **Problem** | Dealership staff answer WhatsApp / Facebook messages by hand. Replies take hours, leads get lost, slots get double-booked, managers have no numbers. |
| **Solution** | An agent that reads each message, finds the intent and details, holds a free slot, drafts a reply in the customer's language, and logs everything, with staff approval and a KPI dashboard. |
| **Result** | 100% of requests saved as leads, 0 double-bookings (enforced by the database), every action logged, 89 automatic tests. Honest weak spot: the rule-based brain recognises only 60% of intents on unseen messages, which is why a Claude brain is built in. |

## Screenshots

**Approval page** — the agent understood a Franco message ("3ayez a3mel test drive lel Jeep Compass yom el sabt el sob7"), held Saturday 10:00, and drafted a reply in Egyptian Arabic. Staff approve, edit or reject.

![Approval page](docs/images/approval.png)

**Branch Manager dashboard** — KPI scorecard with the targets from the business analysis (screenshot taken right after a demo reset, before any staff decisions).

![KPI scorecard](docs/images/dashboard.png)

![Dashboard charts](docs/images/dashboard-charts.png)

## How it works

```mermaid
flowchart TD
    A["Customer message: WhatsApp, Facebook, Instagram, website"] --> B{"Brain: mock rules or Claude"}
    B -->|"sales, test drive, service"| C["Save lead"]
    B -->|"complaint"| G["Escalate with high priority"]
    B -->|"greeting or spam"| F["Draft reply in English or Egyptian Arabic"]
    C --> D{"Booking needed?"}
    D -->|"yes"| E["Check slots: hold 2 hours or suggest 2 nearest times"]
    D -->|"no"| F
    E --> F
    G --> F
    F --> H["Staff approve, edit or reject"]
    H --> I[("SQLite database and action log")]
    I --> J["KPI dashboard"]
```

| Situation | What the agent does |
|---|---|
| Sales question | Saves the lead, drafts a reply, offers a test drive |
| Test drive / service, slot free | **Holds** the slot for 2 hours and asks the customer to confirm |
| Slot not free | Suggests the **2 nearest free times** |
| Car or day missing | Asks a clarifying question |
| Complaint | **High priority**, escalated to customer service |
| Greeting / spam / unclear | Polite "how can we help?", no lead |
| Error (e.g. AI service down) | Message goes to a **manual queue** for staff |

## Results against the business KPIs

| KPI (from the business analysis) | Target | Result in the demo |
|---|---|---|
| Leads saved in the system | 100% | ✅ 100% (26 of 26 real requests) |
| Double-bookings | 0 | ✅ 0, blocked by a database rule and tested |
| Nothing sent without a human | every reply | ✅ by design: every draft waits for approval |
| Correct intent classification (unseen messages) | > 90% | ❌ **60%** with the rule-based brain ([report](docs/accuracy-report.md)); the Claude brain is built but not yet measured |
| Response time (draft → staff decision) | < 5 min | ✅ 2.1 min in the demo (see note in the dashboard section) |

## Business analysis first

The project started with a business analysis, and the code traces back to it (comments mention `FR-…` and `UC-…` IDs).

- [**Business analysis**](docs/business-analysis.md): problem, stakeholders, AS-IS / TO-BE process, use cases, requirements FR-01…FR-10, KPIs, scope
- [**Database design**](docs/database.md): ER diagram, business rules, message life cycle
- [**Accuracy report**](docs/accuracy-report.md): confusion matrix and every wrong answer

[![Use Case Diagram](docs/diagrams/use-case.svg)](docs/diagrams/use-case.svg)

<details>
<summary>Use cases (UC-01 … UC-13)</summary>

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

Each use case is linked to the requirements in [docs/business-analysis.md](docs/business-analysis.md#52-use-cases-and-requirements-traceability).
</details>

## Human approval (human-in-the-loop)

`streamlit run src/approval_app.py` — each staff member sees only their own queue (Sales Rep: sales + test drives, Service Advisor: service, Customer Service: complaints), complaints first:

| Action | Result |
|---|---|
| **Approve** | Reply is final; the held booking is **confirmed** |
| **Edit, then approve** | Edited reply is final; the original draft is kept in the action log |
| **Reject** | Nothing is sent; the held slot is **free** again |
| No decision within 2 hours | The hold **expires** and the slot is freed automatically |

Replies are not really sent yet: connecting WhatsApp / Facebook is a future step (FR-10).

## KPI dashboard (Branch Manager)

`streamlit run src/dashboard_app.py` — live from the database: a KPI scorecard with targets (met / not met), messages by intent and channel, reply status, slots for the next 14 days (free / held / booked), accuracy per intent with the 90% target line, and the complaints list. Every chart has hover details and a data table; colours are colour-blind safe in light and dark mode.

*Note:* the sample messages have invented "received" times, so the demo measures response time as **draft → staff decision** with real clock times.

## Two brains, one agent

The "brain" only *understands* the message; slots, replies, approval and the database are the same for both.

| `USE_MOCK` in `.env` | Brain | Needs |
|---|---|---|
| `true` (default) | `src/mock_brain.py`: keyword rules in English, Arabic and Franco | nothing, free |
| `false` | `src/claude_brain.py`: Claude (`claude-opus-5-5`) with structured outputs | an Anthropic API key with credit |

Both return the same fields (intent, brand, models, date, time, name, phone). With Claude, booking decisions still stay in tested Python code, the customer text is treated as data (never as instructions), and a human approves every reply.
**To use Claude:** create a key at [console.anthropic.com](https://console.anthropic.com) (pay-as-you-go, separate from a Claude.ai subscription), put it in `.env` as `ANTHROPIC_API_KEY=sk-ant-...` and set `USE_MOCK=false`. Never commit `.env` (it is in `.gitignore`).

## Accuracy: honest measurement

The mock brain scores 100% on the 30 sample messages, but its rules were written while looking at them, so that number means nothing. The real test is **40 unseen messages** ([data/test_messages.csv](data/test_messages.csv)), committed to Git **before** the first evaluation:

| Brain | Intent accuracy (unseen) | KPI > 90% | Details (brand, model, date, time, name, phone) |
|---|---|---|---|
| Mock (keyword rules) | **60%** (24/40) | ❌ not met | 98–100% |
| Claude | not measured yet (needs an API key) | – | – |

When customers use words the rules don't know ("بكام", "try the Stelvio", "بتسخن"), the mock brain falls back to *other*; it missed **4 of 7 complaints**, the highest business risk. This is the case for a language model: `python src/evaluate.py --brain claude` measures Claude on the same 40 messages.

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.13 | readable, standard for data and AI |
| Database | SQLite | one file, no server; rules (no double-booking, allowed values) inside the database |
| AI | Anthropic Claude API (`anthropic` SDK), structured outputs | reliable fields instead of free text |
| Screens | Streamlit + Altair | approval page and dashboard in pure Python |
| Tests | `unittest` (89 tests) | every step tested, including a fake Claude client |
| Built with | Claude Code | AI pair-programming, step by step |

## Getting started (Windows)

```powershell
git clone https://github.com/AdhamAwamry/dealerflow-agent.git
cd dealerflow-agent
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python src/database.py                 # build the database with the sample data
python src/agent.py                    # the agent drafts replies for all new messages
streamlit run src/approval_app.py      # approval screen: http://localhost:8501
streamlit run src/dashboard_app.py     # KPI dashboard (second terminal, next free port)
python -m unittest discover tests -v   # run the 89 automatic tests
python src/evaluate.py                 # accuracy test (step 8)
```

Clone into a short folder (for example `Documents\dealerflow-agent`): with very long folder paths, Windows can fail to install packages.

## Project structure

```
dealerflow-agent/
├── data/        fake messages with answer key, unseen test set, slots (README explains every column)
├── docs/        business analysis, use case diagram, database design, accuracy report
├── src/         agent, brains, database, approval page, dashboard, evaluation (README lists every file)
├── tests/       89 automatic tests
├── .env.example settings template (copy to .env; .env is never committed)
└── requirements.txt
```

## What I learned

- **Start from the business problem.** Requirements and KPIs came first; every feature traces back to an FR or UC ID.
- **Design for the AI being wrong.** A human approves every reply, the database blocks double-bookings, errors go to a manual queue.
- **Measure honestly.** A separate, unseen test set turned a misleading 100% into a real 60%, and showed exactly where the rules fail.
- **Keep the AI replaceable.** Mock brain and Claude brain return the same fields, so switching is one setting.
- **Small steps, tested steps.** Each step was built, tested and committed on its own with Claude Code.

## Limitations and next steps

- Measure the Claude brain on the unseen test set (needs API credit) and compare with the 60% baseline.
- Real sign-in and roles for staff (the demo lets anyone pick a role).
- Connect WhatsApp Business / Facebook to really receive and send messages (FR-10).
- Connect to a CRM / ERP such as SAP S/4HANA Sales; a Power BI report on the same SQLite data.

## Roadmap

1. ✅ Business analysis and use case model
2. ✅ Project setup (Git, virtual environment, folder structure)
3. ✅ Sample data: 30 fake messages with answer key + 480 slots
4. ✅ SQLite database: messages, leads, slots, bookings, action log
5. ✅ Agent v1 (mock mode)
6. ✅ Human approval page
7. 🟡 Claude API brain: built and tested with a fake client, not yet run with a real key
8. ✅ Accuracy test on unseen messages
9. ✅ KPI dashboard
10. ✅ Portfolio polish
