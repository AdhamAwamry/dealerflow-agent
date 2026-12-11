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
Today the "brain" is rule-based (**mock mode**, `USE_MOCK=true`); the real Claude API replaces it in a later step.

## Status
- [x] Project setup (folders, virtual environment, Git)
- [x] Sample data: 30 fake messages (English, Arabic, Franco, mixed) with answer key + 480 slots ([data/](data/README.md))
- [x] Database: SQLite with messages, leads, slots, bookings, action log; double-booking blocked by the database ([design](docs/database.md))
- [x] Business analysis (AS-IS / TO-BE, use cases, requirements, KPIs)
- [x] Agent (mock mode): classify → extract → check slots → draft reply → save, 46 automatic tests
- [ ] Claude API integration
- [x] Human approval step: Streamlit screen, approve / edit / reject per role, 2-hour holds
- [ ] KPI dashboard
