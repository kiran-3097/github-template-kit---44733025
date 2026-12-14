"""Generate SYNTHETIC clinic appointment data -> data/appointments.csv

No real patient data is used. The no-show patterns below are planted on purpose
so the dashboard has something to show. They are not real-world findings.
"""
import csv
import random
from pathlib import Path

random.seed(42)
N_ROWS = 300
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
SLOTS = ["Morning", "Afternoon", "Evening"]
DEPARTMENTS = ["General", "Dental", "Eye"]


def lead_days():
    band = random.choices(["short", "mid", "long", "vlong"], weights=[35, 30, 20, 15])[0]
    return {"short": random.randint(0, 3), "mid": random.randint(4, 7),
            "long": random.randint(8, 14), "vlong": random.randint(15, 45)}[band]


rows = []
for i in range(1, N_ROWS + 1):
    weekday = random.choices(WEEKDAYS, weights=[18, 17, 17, 17, 17, 14])[0]
    # Clinic is closed on Saturday evenings -> that heatmap cell is intentionally empty
    slots = ["Morning", "Afternoon"] if weekday == "Saturday" else SLOTS
    slot = random.choice(slots)
    days = lead_days()
    sms = random.choices(["Yes", "No"], weights=[65, 35])[0]
    p = 0.10
    p += 0.0 if days <= 7 else (0.08 if days <= 14 else 0.18)
    p += -0.02 if sms == "Yes" else 0.12
    if slot == "Evening":
        p += 0.04
    if weekday == "Monday" and slot == "Morning":
        p += 0.06
    if weekday == "Friday" and slot == "Evening":
        p += 0.08
    p = max(0.02, min(0.85, p))
    rows.append({
        "appointment_id": f"A{i:04d}",
        "department": random.choices(DEPARTMENTS, weights=[50, 30, 20])[0],
        "weekday": weekday,
        "time_slot": slot,
        "days_booked_ahead": days,
        "sms_sent": sms,
        "no_show": "Yes" if random.random() < p else "No",
    })

out = Path(__file__).resolve().parent.parent / "data" / "appointments.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
print(f"Wrote {len(rows)} rows to {out}")
