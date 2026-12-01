# thrift-compass

Map of thrift stores within 30 miles of Williamsburg, VA. Live at https://thrift-compass.vercel.app

## Run the pipeline

```
uv run python3 pipeline/collect.py
uv run --env-file .env python3 pipeline/google_ids.py
uv run python3 pipeline/osm_hours.py
uv run python3 pipeline/categorize_stores.py
uv run python3 pipeline/clean.py
uv run python3 pipeline/output.py
```

- `google_ids.py` reuses last run's results, so normal runs make 0 Google calls. Once a month, add `--fresh` to search every store again (about 110 calls).
- No `GOOGLE_PLACES_KEY`: it keeps the last run's file and stores show without reviews.
- `output.py` prints a report of bad rows and stops without publishing if the store count drops more than 20%. Check it, then rerun with `--force`.
- Human fixes go in `data/review/overrides.csv` (keep, drop, or fix a name or address).