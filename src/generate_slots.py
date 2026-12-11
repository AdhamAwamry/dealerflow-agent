"""
Create the fake slots table: data/slots.csv  (roadmap step 3)

FR-04: the agent must check available test-drive and service slots.
UC-05 precondition: test-drive slots for the next 14 days exist in the system.

Run it from the project folder (with .venv active):
    python src/generate_slots.py

The output is always the same, because we use a fixed random seed.
"""

import csv
import random
from datetime import date, timedelta
from pathlib import Path

# ---------------- Settings (easy to change) ----------------

START_DATE = date(2026, 12, 12)  # first day with slots ("tomorrow")
NUMBER_OF_DAYS = 14              # UC-05: slots for the next 14 days
CLOSED_WEEKDAY = 4               # Friday (Monday=0 ... Sunday=6): showroom closed

# Demo cars that customers can test drive: (brand, model)
TEST_DRIVE_CARS = [
    ("Mercedes", "C-Class"),
    ("Mercedes", "GLC"),
    ("Lynk & Co", "01"),
    ("Jeep", "Compass"),
    ("Jeep", "Wrangler"),
    ("Alfa Romeo", "Giulia"),
    ("Alfa Romeo", "Tonale"),
]
TEST_DRIVE_TIMES = ["10:00", "12:00", "14:00", "16:00"]  # each test drive = 1 hour

# Each brand has its own service workshop
SERVICE_BRANDS = ["Mercedes", "Lynk & Co", "Jeep", "Alfa Romeo"]
SERVICE_TIMES = ["09:00", "11:00", "13:00"]  # each service slot = 2 hours

BOOKED_SHARE = 0.30  # about 30% of slots are already booked
RANDOM_SEED = 42     # fixed seed -> same table every time

# Special case for testing UC-05 alternative flow 4a ("no free slot that day"):
# every C-Class test drive on the first day is booked (see message M08).
FULLY_BOOKED = ("Mercedes", "C-Class", START_DATE)

OUTPUT_FILE = Path(__file__).parent.parent / "data" / "slots.csv"


# ---------------- Helper ----------------

def add_hours(start_time, hours):
    """'10:00' + 1 hour -> '11:00'"""
    hour, minute = start_time.split(":")
    return f"{int(hour) + hours:02d}:{minute}"


# ---------------- Main program ----------------

def main():
    random.seed(RANDOM_SEED)
    rows = []

    for day_number in range(NUMBER_OF_DAYS):
        day = START_DATE + timedelta(days=day_number)
        if day.weekday() == CLOSED_WEEKDAY:
            continue  # no slots on Friday

        # Test-drive slots: one per demo car per time
        for brand, model in TEST_DRIVE_CARS:
            for start in TEST_DRIVE_TIMES:
                if (brand, model, day) == FULLY_BOOKED:
                    status = "booked"
                elif random.random() < BOOKED_SHARE:
                    status = "booked"
                else:
                    status = "free"
                rows.append(["test_drive", brand, model, day.isoformat(),
                             start, add_hours(start, 1), status])

        # Service slots: one per brand workshop per time (any model of that brand)
        for brand in SERVICE_BRANDS:
            for start in SERVICE_TIMES:
                status = "booked" if random.random() < BOOKED_SHARE else "free"
                rows.append(["service", brand, "", day.isoformat(),
                             start, add_hours(start, 2), status])

    # Write the CSV. "utf-8-sig" lets Excel open it correctly.
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["slot_id", "slot_type", "brand", "car_model",
                         "date", "start_time", "end_time", "status"])
        for number, row in enumerate(rows, start=1):
            writer.writerow([f"S{number:03d}"] + row)

    free = sum(1 for row in rows if row[-1] == "free")
    print(f"Saved {len(rows)} slots ({free} free) to {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
