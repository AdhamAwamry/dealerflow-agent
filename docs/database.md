# CarService Agent — Database Design

**Status:** v1 (roadmap step 4)
**Technology:** SQLite, one file `data/dealerflow.db` (not saved in Git)
**Code:** [`src/database.py`](../src/database.py) · **Tests:** [`tests/test_database.py`](../tests/test_database.py)

## Entity relationship diagram

```mermaid
erDiagram
    LEADS ||--o{ MESSAGES : "sent"
    LEADS ||--o{ BOOKINGS : "has"
    SLOTS ||--o{ BOOKINGS : "is booked by"
    MESSAGES |o--o{ ACTION_LOG : "about"
    LEADS |o--o{ ACTION_LOG : "about"
    BOOKINGS |o--o{ ACTION_LOG : "about"

    MESSAGES {
        text message_id PK
        text received_at
        text channel
        text language
        text text
        text status "new / processed / manual_queue"
        text intent "FR-02"
        int lead_id FK
        text draft_reply "FR-05"
        text final_reply
        text reply_status "FR-08"
    }
    LEADS {
        int lead_id PK
        text created_at
        text name
        text phone
        text brand
        text car_model
        text intent
        text priority "normal / high"
        text status "new / in_progress / closed"
    }
    SLOTS {
        text slot_id PK
        text slot_type "test_drive / service"
        text brand
        text car_model
        text date
        text start_time
        text end_time
        text status "free / held / booked"
    }
    BOOKINGS {
        int booking_id PK
        text created_at
        int lead_id FK
        text slot_id FK
        text status "held / confirmed / cancelled / expired"
        text held_until
    }
    ACTION_LOG {
        int log_id PK
        text created_at
        text actor
        text action
        text message_id FK
        int lead_id FK
        int booking_id FK
        text details
    }
```

## Tables

| Table | One row is… | Requirements |
|---|---|---|
| `messages` | one customer message, and what the agent and the human did with it | FR-01, FR-02, FR-05, FR-08 |
| `leads` | one customer to follow up | FR-03, FR-06, FR-07 |
| `slots` | one test-drive or service time | FR-04 |
| `bookings` | one lead booked into one slot | FR-04 |
| `action_log` | one action by the agent or a staff member | NFR-03 |

## Business rules built into the database

| Rule | How | Linked to |
|---|---|---|
| A slot can have only **one** active booking (held or confirmed) | unique index `one_active_booking_per_slot` | KPI: 0 double-bookings |
| A cancelled booking frees the slot for someone else | the unique index ignores `cancelled` / `expired` | UC-05 flow 6b |
| Only the 5 known intents are allowed | `CHECK` constraint | FR-02 |
| Complaints can be marked high priority | `leads.priority` = `high` | FR-06 |
| A booking must point to a real lead and a real slot | foreign keys | data quality |
| A message the agent cannot handle goes to a manual queue | `messages.status` = `manual_queue` | UC-05 exception 2a |
| The test answer key is **not** stored | only 5 columns of `messages.csv` are loaded | fair accuracy test (step 8) |

## Message life cycle

```mermaid
flowchart LR
    A[new] --> B[agent: intent + draft reply]
    B --> C[pending_approval]
    C -->|approve| D[approved]
    C -->|edit| E[edited]
    C -->|reject| F[rejected]
    D --> G[sent]
    E --> G
    A -->|Claude API down| H[manual_queue]
```

## How to (re)build the database

```powershell
python src/database.py
```

This **deletes** the old database and loads the sample data again. That is fine in version 1, because all data is fake.
