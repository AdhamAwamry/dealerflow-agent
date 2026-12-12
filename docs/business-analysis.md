# CarService Agent — Business Analysis

**Author:** Adham
**Status:** Draft v0.2 (added Use Case model)
**Project type:** Portfolio project — AI agent for a car dealership (built with Claude Code)

---

## 1. Problem Statement

Car dealerships in Egypt receive many customer messages every day through WhatsApp, Facebook, Instagram and the website. Customers ask about car prices, test drives, service bookings and complaints.

Today, sales and service staff read these messages **manually**. When they are busy, messages wait for hours. Some customers never get a reply, and those leads are lost. Lead information is saved in different places (Excel sheets, notebooks, phone chats), so managers cannot see clear numbers.

**Goal:** Build an AI agent that reads every customer message, understands what the customer wants, takes the right first action, and saves everything in one place, while a human stays in control of important decisions.

> ⚠️ Assumption: the AS-IS process below is based on common dealership practice. It should be validated by talking to a real dealership employee.

---

## 2. Stakeholders

| Stakeholder | What they need |
|---|---|
| Customer | A fast and clear reply |
| Sales representative | Fewer repeated questions, ready leads with full details |
| Service advisor | Organized service bookings without double-booking |
| Customer service | Complaints sent to them fast, with full context |
| Branch / Sales manager | Clear KPIs: number of leads, response time, conversion |
| DTO / IT team | A solution that is secure, easy to maintain and can grow |

---

## 3. AS-IS Process (current, manual)

```mermaid
flowchart TD
    A[Customer sends message] --> B[Message waits in inbox]
    B --> C{Staff member free?}
    C -- No --> B
    C -- Yes --> D[Staff reads message]
    D --> E[Staff checks Excel for prices or free slots]
    E --> F[Staff replies or calls customer]
    F --> G[Staff writes lead in Excel or notebook - sometimes forgotten]
    G --> H[Manager collects numbers manually at month end]
```

**Pain points**

1. Slow response time, sometimes several hours.
2. Lost leads: some messages are never answered.
3. Data is in many places, so there is no single source of truth.
4. Double-booking of service slots.
5. Managers have no real-time KPIs.

---

## 4. TO-BE Process (with the AI agent)

```mermaid
flowchart TD
    A[Customer sends message] --> B[AI agent reads message]
    B --> C[Agent classifies intent and extracts details]
    C --> D{Intent?}
    D -- Sales inquiry --> E[Look up car info and draft reply]
    D -- Test drive --> F[Check free slots and propose booking]
    D -- Service booking --> G[Check service slots and propose booking]
    D -- Complaint --> H[Escalate to customer service - high priority]
    D -- Unclear --> I[Ask customer a clarifying question]
    E --> J[Human approves or edits reply]
    F --> J
    G --> J
    J --> K[Reply sent and lead saved in database]
    H --> K
    I --> K
    K --> L[Dashboard updates KPIs]
```

**Key design choice: human-in-the-loop.** The agent prepares the work, but a human approves replies and bookings before they go to the customer. This lowers risk and builds trust in the new system, which is important in any digital transformation.

---

## 5. Use Case Model

The process maps above show **how the work flows**. The use case model shows **who uses the system and what they can do with it**.

[![Use Case Diagram](diagrams/use-case.svg)](diagrams/use-case.svg)

*Click the diagram to open it full size.*

> Note: the AI agent is **not** an actor. It is part of the system (inside the boundary). The Claude API is a **secondary actor**: an external system our system calls.

### 5.1 Actors

| Actor | Type | Description |
|---|---|---|
| Customer | Primary | Sends questions, test-drive and service requests |
| Sales Representative | Primary | Approves or edits replies to sales leads |
| Service Advisor | Primary | Approves service bookings and manages slots |
| Customer Service | Primary | Handles escalated complaints |
| Branch Manager | Primary | Watches KPIs on the dashboard |
| Claude API | Secondary (external system) | Understands the message and helps draft replies |

### 5.2 Use cases and requirements traceability

Each use case is linked to the functional requirements in section 6.

| Use case | Main actor | Requirement(s) |
|---|---|---|
| UC-01 Send Inquiry Message | Customer | FR-01 |
| UC-02 Process Message | System + Claude API | FR-01, FR-07 |
| UC-03 Classify Intent | System | FR-02 |
| UC-04 Extract Customer Details | System | FR-03 |
| UC-05 Request Test Drive | Customer | FR-04 |
| UC-06 Book Service Appointment | Customer | FR-04 |
| UC-07 Check Available Slots | System | FR-04 |
| UC-08 Draft Reply | System | FR-05 |
| UC-09 Approve / Edit Reply | Sales Rep, Service Advisor | FR-08 |
| UC-10 Escalate Complaint | System → Customer Service | FR-06 |
| UC-11 Handle Complaint | Customer Service | FR-06 |
| UC-12 View KPI Dashboard | Branch Manager | FR-09 |
| UC-13 Manage Slots | Service Advisor | FR-04 |

### 5.3 Use case specification — UC-05 Request Test Drive

| Field | Details |
|---|---|
| **ID / Name** | UC-05 Request Test Drive |
| **Primary actor** | Customer |
| **Supporting actors** | Sales Representative, Claude API |
| **Precondition** | Test-drive slots for the next 14 days exist in the system |
| **Trigger** | Customer sends a message asking for a test drive |
| **Postcondition (success)** | A test-drive slot is reserved, the customer gets a confirmation, and the lead is saved |

**Main success flow**
1. Customer sends a message, for example: "I want to test drive the Elantra on Saturday."
2. System classifies the intent as **Test drive** (UC-03).
3. System extracts the car model, preferred day and customer name (UC-04).
4. System checks free slots for that car and day (UC-07).
5. System reserves the slot temporarily and drafts a reply with the time (UC-08).
6. Sales Representative approves the reply (UC-09).
7. System sends the reply, confirms the booking and saves the lead.

**Alternative flows**
- **4a. No free slot on that day:** the system suggests the 2 nearest free slots.
- **3a. Missing details (no car model or day):** the system asks the customer a clarifying question.
- **6a. Sales Rep edits the reply:** the system sends the edited version and logs the change.
- **6b. No approval within 2 hours:** the temporary reservation is released.

**Exception flow**
- **2a. Claude API is not available:** the message is put in a manual queue for staff, and the error is logged.

---

## 6. Requirements

### Functional requirements (what the system must do)

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Read customer messages (Arabic, English or mixed) | Must |
| FR-02 | Classify intent: sales inquiry, test drive, service booking, complaint, other | Must |
| FR-03 | Extract details: name, phone, car model, preferred date/time | Must |
| FR-04 | Check available test-drive and service slots | Must |
| FR-05 | Draft a polite reply in the customer's language | Must |
| FR-06 | Escalate complaints to a human with priority | Must |
| FR-07 | Save every lead and action in one database | Must |
| FR-08 | Let a human approve, edit or reject each draft | Should |
| FR-09 | Show a KPI dashboard | Should |
| FR-10 | Connect to real WhatsApp / Facebook APIs | Could (future) |

### Non-functional requirements (how well it must work)

| ID | Requirement |
|---|---|
| NFR-01 | The agent prepares a response in under 30 seconds |
| NFR-02 | Customer personal data is stored safely and not shared |
| NFR-03 | Every agent action is logged, so we can audit it |
| NFR-04 | The code is simple and documented so another person can maintain it |

---

## 7. KPIs (how we measure success)

| KPI | AS-IS (assumed) | TO-BE target |
|---|---|---|
| Average first response time | Several hours | Under 5 minutes |
| Leads lost without reply | High (unknown) | Close to 0% |
| Leads saved in the system | Partial | 100% |
| Double-bookings | Happen sometimes | 0 |
| Correct intent classification | — | Above 90% on test messages |

---

## 8. Scope

**In scope (version 1)**
- Sample customer messages (realistic test data, not real customers)
- AI agent built in Python with the Claude API, developed using Claude Code
- SQLite database for leads, bookings and logs
- Simple approval screen and KPI dashboard

**Out of scope (version 1)**
- Real WhatsApp / Facebook integration
- Real payment or contract processing
- Connection to a real ERP or CRM (for example SAP S/4HANA). This is listed as a future step.

---

## 9. Future Steps

- Connect to WhatsApp Business API
- Connect to a CRM or ERP (SAP S/4HANA Sales module)
- Add voice-message support
- Power BI dashboard connected to the database
