# data/

Test data for CarService Agent. **All data is fake**: no real customers, names or phone numbers.

The dealership sells **Mercedes, Lynk & Co, Jeep and Alfa Romeo**.
"Today" in the test data is **Friday 2026-12-11** (showroom closed on Fridays).

## messages.csv — 30 fake customer messages + answer key

| Column | Meaning |
|---|---|
| `message_id` | M01 … M30 |
| `received_at` | date and time the message arrived |
| `channel` | whatsapp, facebook, instagram, website |
| `language` | `en` English, `ar` Arabic script, `franco` Arabic in Latin letters, `mixed` |
| `text` | the customer's message |
| `expected_*` | **the correct answer** (intent, brand, model, date, time, name, phone). Empty = not in the message |
| `notes` | why this message is interesting (edge cases) |

Intents (FR-02): `sales_inquiry` (8), `test_drive` (6), `service_booking` (7), `complaint` (5), `other` (4).
Languages: English 11, Arabic 8, Franco 8, mixed 3.

The `expected_*` columns are the answer key for roadmap step 8 (KPI: > 90% correct intent).

Edge cases on purpose: missing details (M11, M12), two intents (M19), two models (M17),
Arabic digits in a phone number (M24), spam (M29), and a fully booked day (M08 → UC-05 flow 4a).

## test_messages.csv — 40 unseen messages for the accuracy KPI (step 8)

Same columns as `messages.csv`. Received on **Monday 2026-12-14**. Written and committed to Git
**before** the first evaluation, and the mock rules were not changed for them, so the score is honest.
Intents: sales 9, test drive 8, service 10, complaint 7, other 6.

## slots.csv — test-drive and service slots (FR-04)

Created by `src/generate_slots.py` (do not edit by hand, change the script and run it again):

```powershell
python src/generate_slots.py
```

- 14 days from 2026-12-12, no Fridays → 12 working days, 480 slots, about 30% already booked.
- **Test drive:** 7 demo cars, 10:00 / 12:00 / 14:00 / 16:00, 1 hour each.
- **Service:** one workshop per brand, 09:00 / 11:00 / 13:00, 2 hours each (`car_model` is empty: any model of that brand).
- Mercedes C-Class is fully booked on 2026-12-12 on purpose.

## Database

`dealerflow.db` is created here by `python src/database.py` (design: [docs/database.md](../docs/database.md)).
It is **not** saved in Git (see `.gitignore`).

> Tip: both CSV files are saved as UTF-8 with BOM, so Excel shows the Arabic text correctly.
