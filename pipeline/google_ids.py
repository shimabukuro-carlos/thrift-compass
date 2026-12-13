"""Finds each store's Google place ID and flags stores Google says are closed or not thrift."""

import csv
import json
import os
import sys
import urllib.request

from clean import OVERRIDES, SAME_SPOT, miles, name_words

FIELDS = "places.id,places.displayName,places.location,places.businessStatus,places.primaryType"

def find(s):
    """Searches Google by name near our pin and returns (google_id, thrift, closed)."""
    here = (float(s["lat"]), float(s["lon"]))
    # search by name, favoring results within 300 m of our pin
    body = {"textQuery": s["name"], "pageSize": 5,
            "locationBias": {"circle": {"center": {"latitude": here[0], "longitude": here[1]},
                                        "radius": 300.0}}}
    req = urllib.request.Request(
        "https://places.googleapis.com/v1/places:searchText",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "X-Goog-Api-Key": os.environ["GOOGLE_PLACES_KEY"],
                 "X-Goog-FieldMask": FIELDS},
    )
    ours = name_words(s["name"])
    for p in json.load(urllib.request.urlopen(req)).get("places", []):
        theirs = name_words(p["displayName"]["text"])
        there = (p["location"]["latitude"], p["location"]["longitude"])
        # same store if it is within SAME_SPOT and one name's words all appear in the other
        if miles(here, there) <= SAME_SPOT and ours and theirs and (ours <= theirs or theirs <= ours):
            thrift = "yes" if p.get("primaryType") == "thrift_store" else "no"
            closed = "yes" if p.get("businessStatus") == "CLOSED_PERMANENTLY" else "no"
            return p["id"], thrift, closed
    print("NOT FOUND:", s["name"], "|", s["address"])
    return "", "no", "no"


OUT = "data/google_ids.csv"
FRESH = "--fresh" in sys.argv  # monthly full run: search every store again

# no key: keep the last run's file untouched, stores just show without reviews
if not os.environ.get("GOOGLE_PLACES_KEY"):
    print("WARNING: no GOOGLE_PLACES_KEY, kept the last", OUT)
    sys.exit()

# reuse results from the last run, including misses
saved = {}
if os.path.exists(OUT) and not FRESH:
    for row in csv.DictReader(open(OUT)):
        saved[row["id"]] = row

# human fixes: a pasted Google ID wins, a moved store searches from its new pin
fixes = {r["id"]: r for r in csv.DictReader(open(OVERRIDES))}

stores = list(csv.DictReader(open("data/raw/overture.csv")))
rows = []
calls = blanks = 0
for s in stores:
    o = fixes.get(s["id"], {})
    if o.get("lat"):
        s["lat"], s["lon"] = o["lat"], o["lon"]
    if o.get("google_id"):
        row = [s["id"], o["google_id"], "no", "no"]
    elif s["id"] in saved:
        r = saved[s["id"]]
        row = [s["id"], r["google_id"], r["thrift"], r["closed"]]
    else:
        row = [s["id"], *find(s)]
        calls += 1
    blanks += not row[1]
    rows.append(row)

# write only after every search worked, so a crash never wipes the last run
with open(OUT, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "google_id", "thrift", "closed"])
    w.writerows(rows)

print("Done |", calls, "Google calls |", blanks, "with no Google ID")