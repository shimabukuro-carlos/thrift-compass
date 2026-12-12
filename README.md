<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.png">
    <img src="docs/logo.png" width="160" alt="Thrift Compass logo: a ring of thrifted clothes with a tie as the compass needle">
  </picture>
</p>

<h1 align="center">Thrift Compass</h1>

<p align="center">
  <b>Every thrift, vintage, and consignment store within 30 miles of Williamsburg, VA, on one map.</b><br>
  <a href="https://thrift-compass.vercel.app">thrift-compass.vercel.app</a>
</p>

<br>

## The problem

Searching "thrift store" on Google Maps around Williamsburg gives you a mix of real thrift stores, pawn shops, antique malls, and places that closed years ago. You then check each one by hand to see if it is open, whether it is a local shop or a chain, and how far it is. Planning a Saturday with four stops means doing that four times and working out the order yourself.

## Features

- Map of 56 stores, colored by kind: thrift, clothing and consignment, vintage
- Search by name or address
- Filters for local or chain, charity shops, and distance from your start
- Start from your location or a spot you tap on the map
- Store pages with open or closed right now, Google rating, top reviews, and directions
- Trip planner: 1 to 6 stops in the shortest order, road route, drive times
- Open the whole trip in Google Maps
- Drag stops to reorder, swap a stop, or remove one
- "New" tag for stores added in the last 30 days
- Phone layout where the sidebar becomes a sheet you drag up and down

<br>

## How it works

The data side is a Python pipeline that rebuilds one file, `web/data/stores.json`. The site reads that file and nothing else, so the map loads fast and costs nothing to host.

```
collect → google_ids → osm_hours → categorize_stores → clean → output → stores.json
```

1. **Collect** (`collect.py`). Pulls every place from [Overture Maps](https://overturemaps.org) inside a box around Williamsburg with DuckDB, trims it to a 30-mile circle, and pulls second-hand and charity shops from OpenStreetMap. The last run found 110 Overture places and 34 OSM shops.
2. **Google IDs** (`google_ids.py`). Looks up each store on the Google Places API and flags the ones Google says are closed or are not thrift stores. Results are saved, so a normal run makes 0 Google calls.
3. **Hours** (`osm_hours.py`). Reads opening hours from OpenStreetMap for the stores that list them. Every other store gets its hours from Google when you open it.
4. **Categories** (`categorize_stores.py`). Decides if a store is independent or a chain and tags it (vintage, consignment, charity).
5. **Clean** (`clean.py`). Checks addresses against the US Census geocoder, removes duplicates, and keeps a store only if something backs it up: a thrift word in the name, an OSM tag, Google's thrift type, or a manual keep. Anything unsure goes to `data/review/unverified.csv` for a person to check instead of onto the map.
6. **Output** (`output.py`). Joins everything into `stores.json` and prints a report of bad rows (no address, outside 30 miles, broken hours). If the store count drops more than 20% since the last run, it stops and does not publish.

**The site** is one page, `web/index.html`, with no framework and no build step. Two small Python functions run on Vercel:

- `api/reviews.py` gets a store's rating, reviews, and hours from Google. It only answers for stores in our list, and the API key never reaches the browser.
- `api/trip_planner.py` orders the trip stops. This is the traveling salesman problem. With 6 stops there are only 720 possible orders, so it checks every one and picks the shortest, which is why the planner caps at 6.

The road route and drive times come from the public [OSRM](https://project-osrm.org) server. If it is down, the trip shows straight lines instead.

<br>

## Testing and validation

### Success criteria

- Every store on the map is backed by at least one check: a thrift word in the name, an OpenStreetMap tag, Google's thrift type, or a manual keep. The last run published 56 stores and held 28 back in `data/review/unverified.csv`.
- Addresses are checked against the US Census geocoder. In our run it matched 101 of 107.
- A normal run makes 0 Google calls because results are saved. A `--fresh` run makes about 110.
- The site never publishes a smaller list by accident: `output.py` stops if the store count falls more than 20% since the last run.
- The trip planner checks every possible order (720 for 6 stops), so the order it returns is the best one, not an estimate.

### When something goes wrong

| Problem | What happens | What to do |
| :--- | :--- | :--- |
| No Google key | `google_ids.py` prints a warning and keeps the last saved results | Add a key to `.env`, or keep going without new reviews |
| A step crashes (download fails, bad file) | `run_all.py` stops at that step and nothing after it runs. The site keeps the last `stores.json` | Read the error, fix it, run again |
| A store can't be verified | It goes to `unverified.csv` instead of the map | Check it and mark it keep or drop in `overrides.csv` |
| Google says a store closed | `clean.py` prints `CLOSED on Google` and leaves it off | Mark it keep in `overrides.csv` if Google is wrong |
| Duplicate stores | `clean.py` prints `DUPLICATE` and keeps one | Nothing, unless it kept the wrong one |
| Hours OSM can't read | `osm_hours.py` prints `SKIPPED`. The store gets its hours from Google instead | Nothing |
| Missing address, store outside 30 miles, or broken hours | `output.py` lists it in the run report | Fix it in `overrides.csv` |
| Store count drops more than 20% | `output.py` prints `STOPPED` and the site is not updated | Check the report, then rerun `output.py --force` if the drop is real |
| Routing server down | The trip shows straight lines instead of roads | Nothing, it comes back on its own |

<br>

## Built with

| Part | Tools |
| :--- | :--- |
| Data pipeline | Python 3.12, pandas, DuckDB, censusgeocode, geopy |
| Data sources | Overture Maps, OpenStreetMap, Google Places API, US Census geocoder |
| Site | HTML, CSS, JavaScript, Leaflet, MapLibre GL, OpenFreeMap tiles |
| Routing | OSRM |
| Hosting | Vercel (static site + Python functions) |

<br>

## Screenshots

<p align="center">
  <img src="docs/map.png" width="760" alt="Thrift Compass on a laptop: the map of stores around Williamsburg with the sidebar open">
</p>

| Store page | Trip planner |
| :---: | :---: |
| <img src="docs/store.png" width="100%" alt="A store page with hours and Google reviews"> | <img src="docs/trip.png" width="100%" alt="A six-stop trip drawn on the map with drive times"> |
| **Filters** | **On a phone** |
| <img src="docs/filters.png" width="100%" alt="The filter chips open in the sidebar"> | <img src="docs/phone.png" width="240" alt="The site on a phone with the sheet pulled up"> |

<br>

## Quick start

You need [uv](https://docs.astral.sh/uv/) and an internet connection. From a terminal:

```
git clone https://github.com/shimabukuro-carlos/thrift-compass.git
cd thrift-compass
uv sync
uv run python3 pipeline/run_all.py
uv run python3 -m http.server -d web
```

Open http://localhost:8000 to see the map.

That runs without a Google key. The pipeline reuses the Google results saved in `data/google_ids.csv` and prints a warning. If you have a Google Places API key, put it in a file called `.env` as `GOOGLE_PLACES_KEY=your-key` and run this instead:

```
uv run --env-file .env python3 pipeline/run_all.py
```

The map and the store list work locally. Reviews and the trip planner are Vercel functions, so they only run on the live site or under `vercel dev`.

<details>
<summary>Running one step at a time</summary>

```
uv run python3 pipeline/collect.py
uv run --env-file .env python3 pipeline/google_ids.py
uv run python3 pipeline/osm_hours.py
uv run python3 pipeline/categorize_stores.py
uv run python3 pipeline/clean.py
uv run python3 pipeline/output.py
```

- Once a month, run `google_ids.py --fresh` to search every store again (about 110 Google calls).
- With no key, `google_ids.py` keeps the last run's file and stores show without reviews.
- If `output.py` stops because of a big drop, check its report, then rerun it with `--force`.
- Manual fixes go in `data/review/overrides.csv`: keep a store, drop it, or fix a name or address.

</details>

<br>

## What's in the repo

```
pipeline/          the six data steps + run_all.py
data/raw/          what collect.py downloaded
data/review/       overrides.csv (manual fixes), unverified.csv (stores to check)
data/              in-between files: clean.csv, google_ids.csv, store_categories.csv, store_hours.csv
recommendations/   Caroline's recommend_stores(), the filter rules the site uses
web/index.html     the whole site
web/api/           reviews.py and trip_planner.py (Vercel functions)
web/data/          stores.json, the one file the site reads
```

<br>

## Who built what

**Carlos Shimabukuro**: the pipeline (collect, Google IDs, hours, clean, output, run_all), the site, the reviews function, and the Vercel deploy.

**Caroline**: store categories, the recommendation rules behind the filters, the trip planner, and the Google Maps trip link.

Built for DATA 440 at William & Mary, Fall 2026, with Dr. Ron Smith.

<br>

## Data credits

Store data from [Overture Maps Foundation](https://overturemaps.org) and [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Ratings, reviews, and some hours from Google. Address checks from the US Census Bureau geocoder. Map tiles from [OpenFreeMap](https://openfreemap.org), routes from [OSRM](https://project-osrm.org).
