"""Vercel function: returns a store's Google rating, top 3 reviews, and hours, only for stores in our list."""

import json
import os
import re
import urllib.request
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs


def known_ids():
    """The Google place IDs in our own store list. Only these get looked up, so nobody can spend the key on other places."""
    try:
        with open(os.path.join(os.path.dirname(__file__), "..", "data", "stores.json")) as f:
            return {s["google_id"] for s in json.load(f) if s.get("google_id")}
    except OSError:
        return None  # file not bundled: fall back to the shape check below


KNOWN = known_ids()


def allowed(place_id):
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}", place_id or ""):
        return False
    return KNOWN is None or place_id in KNOWN


def minute_of_week(point):
    return point["day"] * 1440 + point["hour"] * 60 + point.get("minute", 0)


def weekly_hours(place):
    """Google's hours as [[open, close], ...] in minutes since Sunday midnight."""
    hours = []
    for period in place.get("regularOpeningHours", {}).get("periods", []):
        # a period with no close means open all the time
        if "close" not in period:
            return [[0, 10080]]
        start, end = minute_of_week(period["open"]), minute_of_week(period["close"])
        # Saturday night into Sunday morning
        if end <= start:
            end += 10080
        hours.append([start, end])
    return hours


def get_reviews(place_id):
    req = urllib.request.Request(
        f"https://places.googleapis.com/v1/places/{place_id}",
        headers={"X-Goog-Api-Key": os.environ["GOOGLE_PLACES_KEY"],
                 "X-Goog-FieldMask": "rating,userRatingCount,reviews,googleMapsUri,regularOpeningHours"})
    with urllib.request.urlopen(req, timeout=10) as r:
        place = json.load(r)
    return {
        "rating": place.get("rating"),
        "count": place.get("userRatingCount"),
        "url": place.get("googleMapsUri"),
        "hours": weekly_hours(place),
        "reviews": [{"author": rv["authorAttribution"]["displayName"],
                     "rating": rv["rating"],
                     "text": rv.get("text", {}).get("text", "")}
                    for rv in place.get("reviews", [])
                    if "rating" in rv and "displayName" in rv.get("authorAttribution", {})][:3],
    }


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        place_id = parse_qs(urlparse(self.path).query).get("id", [None])[0]
        if not allowed(place_id):
            body, status = {"error": "Unknown store"}, 400
        else:
            try:
                body, status = get_reviews(place_id), 200
            except Exception:
                body, status = {"error": "Reviews not available"}, 502
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())


if __name__ == "__main__":
    print(json.dumps(get_reviews("ChIJKTx6LCXlsIkRwrG-oSsRs5E"), indent=2))