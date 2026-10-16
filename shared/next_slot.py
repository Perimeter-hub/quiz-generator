#!/usr/bin/env python3
"""Prints the next free publishing slot (LA time, ISO) from the weekly schedule.
Mon 15:00, Wed 15:00, Fri 12:00, Sun 10:00. Used slots are recorded in shared/schedule.json.
Usage: next_slot.py            -> prints next free main-video slot
       next_slot.py --short X  -> prints X + 45 minutes
       next_slot.py --reserve ISO  -> marks slot as used"""
import sys, json, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
LA = ZoneInfo("America/Los_Angeles")
SLOTS = {0: (15, 0), 2: (15, 0), 4: (12, 0), 6: (10, 0)}
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "schedule.json")
used = json.load(open(F)) if os.path.exists(F) else []
if len(sys.argv) > 2 and sys.argv[1] == "--short":
    print((datetime.fromisoformat(sys.argv[2]) + timedelta(minutes=45)).isoformat()); sys.exit()
if len(sys.argv) > 2 and sys.argv[1] == "--reserve":
    used.append(sys.argv[2]); json.dump(sorted(set(used)), open(F, "w")); sys.exit()
d = datetime.now(LA) + timedelta(hours=2)
for i in range(60):
    day = (d + timedelta(days=i)).date()
    if day.weekday() in SLOTS:
        h, m = SLOTS[day.weekday()]
        t = datetime(day.year, day.month, day.day, h, m, tzinfo=LA)
        if t > d and t.isoformat() not in used:
            print(t.isoformat()); break
