# CarService Agent — Accuracy Report

**Brain:** mock brain (rule-based) · **Generated:** 2026-12-11 · **Created by:** `python src/evaluate.py --report docs/accuracy-report.md`

KPI from the business analysis: **more than 90% correct intent classification**.
Only the **test set** counts: the mock brain's rules were written while looking at the
tuning set, and the test set was committed to Git before the first evaluation.
## Tuning set (rules were written on these)

File: `data/messages.csv` (30 messages)

**Intent accuracy 100% (30/30) - KPI > 90%: PASS**

| Field | Correct | Accuracy |
|---|---|---|
| intent | 30/30 | 100% |
| brand | 30/30 | 100% |
| model | 29/30 | 97% |
| date | 30/30 | 100% |
| time | 30/30 | 100% |
| name | 30/30 | 100% |
| phone | 30/30 | 100% |

**Confusion matrix** (rows = correct intent, columns = brain's answer)

| correct ↓ / predicted → | sales_inquiry | test_drive | service_booking | complaint | other |
|---|---|---|---|---|---|
| **sales_inquiry** | 8 | · | · | · | · |
| **test_drive** | · | 6 | · | · | · |
| **service_booking** | · | · | 7 | · | · |
| **complaint** | · | · | · | 5 | · |
| **other** | · | · | · | · | 4 |

**Recognised per intent (recall)**

| Intent | Recognised |
|---|---|
| sales_inquiry | 8/8 |
| test_drive | 6/6 |
| service_booking | 7/7 |
| complaint | 5/5 |
| other | 4/4 |

**Wrong intents (0)**

None.

<details><summary>Other field errors (1)</summary>

| ID | Field | Correct | Brain said |
|---|---|---|---|
| M19 | model | Compass | Compass; Wrangler |

</details>

## Test set (unseen, counts for the KPI)

File: `data/test_messages.csv` (40 messages)

**Intent accuracy 60% (24/40) - KPI > 90%: FAIL**

| Field | Correct | Accuracy |
|---|---|---|
| intent | 24/40 | 60% |
| brand | 40/40 | 100% |
| model | 40/40 | 100% |
| date | 39/40 | 98% |
| time | 40/40 | 100% |
| name | 40/40 | 100% |
| phone | 40/40 | 100% |

**Confusion matrix** (rows = correct intent, columns = brain's answer)

| correct ↓ / predicted → | sales_inquiry | test_drive | service_booking | complaint | other |
|---|---|---|---|---|---|
| **sales_inquiry** | 5 | · | · | · | 4 |
| **test_drive** | · | 5 | · | · | 3 |
| **service_booking** | · | · | 6 | · | 4 |
| **complaint** | 1 | · | 1 | 3 | 2 |
| **other** | 1 | · | · | · | 5 |

**Recognised per intent (recall)**

| Intent | Recognised |
|---|---|
| sales_inquiry | 5/9 |
| test_drive | 5/8 |
| service_booking | 6/10 |
| complaint | 3/7 |
| other | 5/6 |

**Wrong intents (16)**

| ID | Correct | Brain said | Message |
|---|---|---|---|
| T02 | sales_inquiry | other | بكام الجيب رانجلر موديل السنة دي؟ |
| T05 | sales_inquiry | other | Do you accept trade-ins? I have a 2019 Corolla and I'm interested in the Tonale. |
| T06 | sales_inquiry | other | ممكن تبعتلي الـ catalogue بتاع الـ Stelvio؟ |
| T08 | sales_inquiry | other | el E-Class el gedida nazla emta masr? |
| T09 | test_drive | other | I'd like to try the Stelvio this weekend before deciding. |
| T10 | test_drive | other | عايز أسوق الجوليا قبل ما أشتريها، ينفع يوم الخميس؟ |
| T16 | test_drive | other | Hello, my husband wants to test the Tonale. Is Thursday at 2pm possible? |
| T17 | service_booking | other | My Grand Cherokee needs its 40,000 km check, can I come Thursday? |
| T18 | service_booking | other | العربية الكومباس بتسخن ومحتاج حد يشوفها |
| T22 | service_booking | other | There's a warning light on the dashboard of my Giulia. When can you check it? |
| T23 | service_booking | other | عايز أغير زيت العربية المرسيدس بكرة |
| T26 | complaint | other | I've been waiting 3 weeks for a spare part for my E-Class. This is ridiculous! |
| T27 | complaint | sales_inquiry | عايز أكلم المدير، خدمة العملاء عندكم زفت ومحدش فاهم حاجة |
| T28 | complaint | other | ana mestany men 10 ayam w mafish 7ad byrod 3alaya |
| T29 | complaint | service_booking | The service center scratched my Stelvio during the oil change. I want this fixed and an apology. |
| T36 | other | sales_inquiry | Do you have any job openings for mechanics? |

<details><summary>Other field errors (1)</summary>

| ID | Field | Correct | Brain said |
|---|---|---|---|
| T33 | date | (empty) | 2026-12-15 |

</details>
