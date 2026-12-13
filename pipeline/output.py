"""Joins the clean stores with Google IDs, categories, and hours into web/data/stores.json."""

import json
import os
import sys
from datetime import date

import duckdb

from clean import miles

OUT = "web/data/stores.json"
HOME = (37.2707, -76.7075)  # Williamsburg
MAX_DROP = 0.2  # stop if we lose more than 20% of stores since the last run
FORCE = "--force" in sys.argv  # publish anyway once a big drop is checked by hand

result = duckdb.sql("""
    SELECT o.id, o.name, o.address, o.city, o.category, o.lat, o.lon, g.google_id,
           c.ownership, c.tags, h.hours
    FROM 'data/clean.csv' o
    LEFT JOIN 'data/google_ids.csv' g ON o.id = g.id
    LEFT JOIN 'data/store_categories.csv' c ON o.id = c.id
    LEFT JOIN read_csv('data/store_hours.csv', types={'hours': 'VARCHAR'}) h ON o.id = h.id
    WHERE o.operating_status IS DISTINCT FROM 'permanently_closed'
""")
stores = [dict(zip(result.columns, row)) for row in result.fetchall()]

# run report: flag bad rows, never fix them silently
for s in stores:
    if not s["address"]:
        print("NO ADDRESS:", s["name"])
    # 31, not 30: collect.py's distance math is rougher, so allow a mile of slack
    if miles(HOME, (float(s["lat"]), float(s["lon"]))) > 31:
        print("OUTSIDE 30 MI:", s["name"], "|", s["city"])
    if s["hours"] and not all(0 <= a < b for a, b in json.loads(s["hours"])):
        print("BAD HOURS:", s["name"], "|", s["hours"])
print(sum(not s["google_id"] for s in stores), "stores with no Google ID")

last = len(json.load(open(OUT))) if os.path.exists(OUT) else 0

# give date the store first appeared in dataset
# known stores keep date they have
old = json.load(open(OUT)) if os.path.exists(OUT) else []
known = {s['id']: s.get('added') for s in old}
today = date.today().isoformat()
for s in stores:
    if s['id'] in known:
        s['added'] = known[s['id']]
    elif old:
        s['added'] = today
        print("New store:", s['name'])
    else:
        s['added'] = None

print("Stores:", last, "->", len(stores))
if last and len(stores) < last * (1 - MAX_DROP) and not FORCE:
    print("STOPPED: lost more than 20% of stores, site not updated. Check, then rerun with --force")
    sys.exit(1)

# one store per line so a git diff shows exactly which stores changed
with open(OUT, "w") as f:
    f.write("[\n" + ",\n".join(json.dumps(s) for s in stores) + "\n]\n")
print("Wrote", OUT)