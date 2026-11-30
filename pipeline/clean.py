"""Cleans the raw Overture list: drops closed stores, fixes addresses, removes duplicates."""

import csv
import math
import re
import string

import censusgeocode

RAW = "data/raw/overture.csv"
CLEAN = "data/clean.csv"
SAME_SPOT = 0.1  # if two stores are this many miles close it is the same store. 
COMMON_WORDS = {"thrift", "store", "stores", "shop", "the", "and", "of", "inc", "llc"}
ALIASES = {"disabled american veterans": "dav",
           "childrens hospital of the kings daughters": "chkd",
           "2nd": "second"}
OSM = "data/raw/osm.tsv"
OVERRIDES = "data/review/overrides.csv"
UNVERIFIED = "data/review/unverified.csv"
GOOGLE = "data/google_ids.csv"
THRIFT_WORDS = re.compile(r"thrift|consign|resale|second ?hand|vintage|goodwill|\bdav\b"
                          r"|disabled american|plato|once upon a child|twice", re.I)
NOT_THRIFT = re.compile(r"furniture|outlet|pawn", re.I)  # Google or OSM alone can't let these in

def miles(a, b):
    """Distance in miles between two (lat, lon) points."""
    dy = (a[0] - b[0]) * 69
    dx = (a[1] - b[1]) * 69 * math.cos(math.radians(a[0]))
    return math.hypot(dx, dy)

def name_words(name):
    """Shortens a store name to the words that identify it."""
    text = re.sub(r"[^a-z0-9]+", " ", name.lower().replace("'", ""))
    for long_name, short in ALIASES.items():
        text = text.replace(long_name, short)
    return set(text.split()) - COMMON_WORDS

#print(name_words("Disabled American Veterans Thrift Store"))
#print(name_words("DAV Thrift Store"))
#print(name_words("Goodwill Industries International, Inc."))

#def load():
    """Reads the raw Overture list without the permanently closed stores."""
    return [s for s in csv.DictReader(open(RAW))
            if s["operating_status"] != "permanently_closed"]

def standardize(stores):
    """Replaces each address with the Census version and marks it verified."""
    rows = [{"id": s["id"], "street": s["address"], "city": s["city"],
             "state": "VA", "zip": s["zip"][:5]} for s in stores]
    census = censusgeocode.CensusGeocode(benchmark="Public_AR_Current")
    results = {r["id"]: r for r in census.addressbatch(rows, returntype="locations")}

    for s in stores:
        r = results.get(s["id"])
        if r and r["match"]:
            street, city, state, zip_code = r["parsed"].split(", ")
            unit = re.search(r"(#\s*\w+|\b(?:Ste|Suite|Unit)\.?\s*\w+)", s["address"])
            s["address"] = string.capwords(street) + (" " + unit.group(1) if unit else "")
            s["city"] = string.capwords(city)
            s["zip"] = zip_code
            s["verified"] = "yes"
        else:
            s["verified"] = "no"  # keep Overture's address
    print("Census matched:", sum(s["verified"] == "yes" for s in stores), "of", len(stores))
    return stores

#stores = [s for s in csv.DictReader(open(RAW))
#          if s["operating_status"] != "permanently_closed"]
#stores = standardize(stores)
#for s in stores[:5]:
#   print(s["name"], "|", s["address"], "|", s["city"], s["zip"], s["verified"])

def is_duplicate(a, b):
    """Two stores are the same if they sit within SAME_SPOT and share a name."""
    close = miles((float(a["lat"]), float(a["lon"])),
                  (float(b["lat"]), float(b["lon"]))) <= SAME_SPOT
    wa, wb = name_words(a["name"]), name_words(b["name"])
    return close and wa and wb and (wa <= wb or wb <= wa)


def dedupe(stores):
    """Keeps the copy of each store Overture is most confident in."""
    stores = sorted(stores, key=lambda s: float(s["confidence"] or 0), reverse=True)
    kept = []
    for s in stores:
        twin = next((k for k in kept if is_duplicate(s, k)), None)
        if twin:
            print("DUPLICATE:", s["name"], "|", s["address"], "-> kept", twin["name"])
        else:
            kept.append(s)
    return kept

# Tests: uncomment one at a time
#raw = [s for s in csv.DictReader(open(RAW)) if s["operating_status"] != "permanently_closed"]
# print(name_words("DAV Thrift Store"))  # {'dav'}
# print(len(standardize(raw)))  # Census matched: 101 of 107
#print(len(dedupe(raw)))  # 4 DUPLICATE lines, then 103

def tidy_name(name):
    """Trims spaces and junk endings like ', Inc.' or '- Williamsburg, VA'."""
    name = re.sub(r"\s*-\s*[A-Za-z ]+, VA$", "", name.strip())
    return re.sub(r",?\s+(Inc|LLC)\.?$", "", name, flags=re.I)

def keep_thrift(stores):
    """Keeps stores with a thrift name, OSM tag, Google thrift type, or a keep override."""
    overrides = {r["id"]: r for r in csv.DictReader(open(OVERRIDES))}
    google = {r["id"]: r for r in csv.DictReader(open(GOOGLE))}
    osm = [{"name": o["name"], "lat": o["@lat"], "lon": o["@lon"]}
           for o in csv.DictReader(open(OSM), delimiter="\t") if o["shop"] == "second_hand"]
    kept, unverified = [], []
    for s in stores:
        o = overrides.get(s["id"], {})
        g = google.get(s["id"], {})
        if o.get("action") == "drop":
            continue
        if g.get("closed") == "yes" and o.get("action") != "keep":
            print("CLOSED on Google:", s["name"], "|", s["address"])
            continue
        s["name"] = o.get("name") or tidy_name(s["name"])
        if o.get("address"):
            s["address"], s["lat"], s["lon"] = o["address"], o["lat"], o["lon"]
        if (o.get("action") == "keep" or THRIFT_WORDS.search(s["name"])
                or (not NOT_THRIFT.search(s["name"])
                    and (g.get("thrift") == "yes" or any(is_duplicate(s, x) for x in osm)))):
            kept.append(s)
        else:
            unverified.append(s)

    with open(UNVERIFIED, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "name", "address", "city"], extrasaction="ignore")
        w.writeheader()
        w.writerows(unverified)
    print("Kept", len(kept), "| unverified", len(unverified), "->", UNVERIFIED)
    return kept

def check_google(stores):
    """Drops stale copies Google can't find and prints stores sharing a Google ID."""
    google = {r["id"]: r["google_id"] for r in csv.DictReader(open(GOOGLE))}
    found = [s for s in stores if google.get(s["id"])]
    kept, seen = [], {}
    for s in stores:
        gid = google.get(s["id"])
        if gid:
            if gid in seen:
                print("SHARED ID:", s["name"], "and", seen[gid])
            seen[gid] = s["name"]
            kept.append(s)
            continue
        wa = name_words(s["name"])
        twin = next((f for f in found if f["city"] == s["city"] and wa
                     and (wa <= name_words(f["name"]) or name_words(f["name"]) <= wa)), None)
        if twin:
            print("STALE:", s["name"], "|", s["address"], "-> has ID at", twin["address"])
        else:
            kept.append(s)
    return kept

def run():
    """Cleans the raw list and saves it to data/clean.csv."""
    stores = [s for s in csv.DictReader(open(RAW))
              if s["operating_status"] != "permanently_closed"]
    stores = keep_thrift(stores)
    stores = standardize(stores)
    stores = dedupe(stores)
    stores = check_google(stores)

    with open(CLEAN, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=stores[0].keys())
        w.writeheader()
        w.writerows(stores)
    print("Wrote", CLEAN, "with", len(stores), "stores")


if __name__ == "__main__":
    run()