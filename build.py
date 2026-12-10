#!/usr/bin/env python3
"""Find the next 3-week rack opening in Booqable and write availability.json.

Reads BOOQABLE_API_TOKEN (and optional BOOQABLE_COMPANY, default
"forty-elephants") from the environment. Never prints the token.

For each rack type it walks forward one store day at a time and asks
Booqable's inventory_levels endpoint how many racks are free for the whole
booking window (drop-off 10 AM on day 1, pickup 6 PM on day 21). The first
day with at least one free rack is the "next available" start date.

Booqable's operating rules are respected: a start date is skipped if the
drop-off or the pickup falls outside the store's Booqable hours or inside an
"away" period (e.g. the holiday closure).
"""
import datetime as dt
import json
import os
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Chicago")
RACKS = {
    "small": {"name": "Small Rack", "product_id": "f108340c-841b-417f-a924-528178f4ba62"},
    "full": {"name": "Full Rack", "product_id": "9c733951-c5ff-4590-b533-18b63523fb4f"},
}
BOOKING_DAYS = 21                 # racks are booked in 3-week blocks
DROP_OFF = dt.time(10, 0)
PICKUP = dt.time(18, 0)
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
LEAD_DAYS = 1                     # earliest start is tomorrow
HORIZON_DAYS = 180                # stop looking after ~6 months


def api(path, params):
    company = os.environ.get("BOOQABLE_COMPANY") or "forty-elephants"
    if not company.replace("-", "").isalnum():  # env may hold a UUID or slug
        company = "forty-elephants"
    url = f"https://{company}.booqable.com/api/4/{path}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={
        "Authorization": "Bearer " + os.environ["BOOQABLE_API_TOKEN"],
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def free_racks(product_id, start):
    # Booqable stores these bookings as wall-clock times tagged UTC
    # (10:00 drop-off, 18:00 pickup), so query the same way.
    end = start + dt.timedelta(days=BOOKING_DAYS - 1)
    d = api("inventory_levels", {
        "filter[item_id]": product_id,
        "filter[from]": f"{start.isoformat()}T10:00:00Z",
        "filter[till]": f"{end.isoformat()}T18:00:00Z",
    })
    rows = d.get("data") or []
    return sum(r["attributes"].get("location_available", 0) for r in rows), end


def load_rules():
    """Opening hours per weekday and away (closed) periods from Booqable."""
    hours, away = {}, []
    for r in api("operating_rules", {"page[size]": 100}).get("data", []):
        a = r["attributes"]
        if a.get("data_type") == "hours":
            for wd, h in (a.get("data") or {}).items():
                hours.setdefault(wd, []).append(
                    (dt.time.fromisoformat(h["from"]), dt.time.fromisoformat(h["till"])))
        elif a.get("data_type") == "away":
            w = (a.get("data") or {}).get("away") or {}
            away.append((dt.datetime.fromisoformat(w["from"]), dt.datetime.fromisoformat(w["till"])))
    if not hours:  # fall back to Wed-Sun if Booqable has no hours set
        hours = {wd: [(dt.time(8), dt.time(18, 15))] for wd in WEEKDAYS[2:]}
    return hours, away


def store_open(rules, when):
    hours, away = rules
    if not any(f <= when.time() <= t for f, t in hours.get(WEEKDAYS[when.weekday()], [])):
        return False
    # Closed from just after "from" through "till" (reopen the next morning).
    return not any(f < when <= t for f, t in away)


def next_opening(product_id, today, rules):
    day = today + dt.timedelta(days=LEAD_DAYS)
    last = today + dt.timedelta(days=HORIZON_DAYS)
    while day <= last:
        end_day = day + dt.timedelta(days=BOOKING_DAYS - 1)
        if (store_open(rules, dt.datetime.combine(day, DROP_OFF))
                and store_open(rules, dt.datetime.combine(end_day, PICKUP))):
            n, end = free_racks(product_id, day)
            if n > 0:
                return {"start": day.isoformat(), "end": end.isoformat(), "free": n}
        day += dt.timedelta(days=1)
    return None


def main(out):
    now = dt.datetime.now(TZ)
    rules = load_rules()
    result = {"updated": now.isoformat(timespec="minutes"), "booking_days": BOOKING_DAYS, "racks": {}}
    for key, rack in RACKS.items():
        result["racks"][key] = {"name": rack["name"], "next": next_opening(rack["product_id"], now.date(), rules)}
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "availability.json")
