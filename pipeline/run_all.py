"""Runs the whole pipeline in order. Stops at the first script that fails."""
import subprocess
import sys

STEPS = ["collect.py", "google_ids.py", "osm_hours.py",
         "categorize_stores.py", "clean.py", "output.py"]

for step in STEPS:
    print("==>", step)
    subprocess.run([sys.executable, "pipeline/" + step], check=True)