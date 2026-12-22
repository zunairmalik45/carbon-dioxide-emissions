"""Tests app.py with every year and every country, using your own data files.

Put this file next to app.py, then run:   python test_dashboard.py
Results are printed and saved to test_results.csv.
"""
import gc
import hashlib
import json
import logging

import pandas as pd
from streamlit.testing.v1 import AppTest

logging.disable(logging.WARNING)


def read_page(app):
    charts = []
    for element in app.get("plotly_chart"):
        spec = json.loads(element.proto.spec)
        charts.append(hashlib.md5(json.dumps(spec["data"]).encode()).hexdigest())
    return {
        "charts": charts,
        "warnings": [w.value for w in app.warning],
        "errors": [e.value for e in app.error] + [e.message for e in app.exception],
    }


def record(kind, value, page):
    status = "ERROR" if page["errors"] else ("NO DATA NOTE" if page["warnings"] else "OK")
    return {
        "test": kind, "value": value, "status": status,
        "charts_shown": len(page["charts"]),
        "message": " | ".join(page["errors"] + page["warnings"]),
    }


app = AppTest.from_file("app.py", default_timeout=120).run()
start = read_page(app)
if start["errors"]:
    raise SystemExit(f"The app does not start: {start['errors']}")

slider = app.sidebar.slider[0]
first, last = int(slider.min), int(slider.max)
rows = []

for year in range(first, last + 1):
    app.sidebar.slider[0].set_value(year)
    app.run()
    rows.append(record("year", year, read_page(app)))

app.sidebar.slider[0].set_value(last)
for number, country in enumerate(app.sidebar.selectbox[0].options):
    if number % 40 == 0:  # start fresh now and then to keep memory use low
        app = AppTest.from_file("app.py", default_timeout=120).run()
        gc.collect()
    app.sidebar.selectbox[0].set_value(country)
    app.run()
    rows.append(record("country", country, read_page(app)))

results = pd.DataFrame(rows)
results.to_csv("test_results.csv", index=False, encoding="utf-8-sig")
print(results.groupby(["test", "status"]).size().to_string())
print("\nErrors:", int((results["status"] == "ERROR").sum()))
print("'NO DATA NOTE' means the dashboard correctly told the user that a value is missing.")

# Connected views: does each chart change when a filter changes?
if len(start["charts"]) == 8:
    names = ["Map", "Trend", "Top 10", "Fuels", "GDP scatter", "Changes", "Per person", "Cumulative"]
    app = AppTest.from_file("app.py", default_timeout=120).run()
    app.sidebar.slider[0].set_value(2010).run()
    by_year = read_page(app)["charts"]
    app.sidebar.slider[0].set_value(last)
    app.sidebar.selectbox[0].set_value("Germany").run()
    by_country = read_page(app)["charts"]
    print("\nChart changes when the filter changes:")
    for i, name in enumerate(names):
        print(f"  {name:12} year: {'yes' if by_year[i] != start['charts'][i] else 'NO':4}"
              f" country: {'yes' if by_country[i] != start['charts'][i] else 'NO'}")
