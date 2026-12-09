# OpsPulse

**A parcel-delay dashboard that distinguishes a late delivery from missing evidence about its journey.**

A dispatcher needs to decide what to investigate first. OpsPulse ranks overdue parcels, shows the last recorded scan, and makes missing tracking events visible instead of quietly treating them as zero dwell time. All parcels and events are synthetic; the South African cities are labels, not data from actual carriers.

## Run the demo

Requires Python 3.11+ with SQLite 3.38+ (run `python -c "import sqlite3; print(sqlite3.sqlite_version)"` to check). No external packages or credentials.

```sh
python pipeline.py
python -m http.server 8000 --directory build --bind 127.0.0.1
```

Open <http://127.0.0.1:8000>. Select a hub and **Overdue**, and inspect the oldest overdue parcels first. The dashboard loads relative JSON; use the command above instead of double-clicking the HTML. It can also be hosted as a static folder, with fictional data only.

```sh
python -m unittest discover -s tests -v
python pipeline.py --seed 17 --count 300 --output build
```

## Data flow and metrics

1. A fixed-seed Python generator injects exact duplicate events, scan gaps and shuffled arrival order.
2. SQLite checks the snapshot cutoff, drops exact duplicates on parcel/hub/event/timestamp, then orders by **event time**, not upload order. A deterministic event-type precedence breaks equal-time ties.
3. SQL emits one row per parcel. The browser reads that data plus quality totals; analysts can import the same rows into Power BI using the [report recipe](power-bi/README.md).

| Metric | Rule |
|---|---|
| Open overdue | No recorded delivery by the fixed cutoff and due time strictly before cutoff |
| On-time delivery | Number recorded delivered by their deadline divided by all recorded deliveries; blank if none |
| Closed hub dwell | Hours from observed arrival to observed departure, only if the pair is internally consistent |
| Observed open dwell | Time since recorded arrival for parcels whose last scan is arrival; may be overstated if departure scan was missed |
| Scan gap | Missing or inconsistent evidence in a scan sequence that has already progressed; not every unfinished parcel has a gap |
| Late-order rows | Deduplicated scan event time earlier than the latest event time already seen for that parcel in ingestion order |

`build/raw_scans.csv` preserves simulated ingestion order. `build/parcel_metrics.csv` is the Power BI input; `build/snapshot.json` supplies dashboard data. Generated files are ignored by Git.

## Decisions and limitations

- A missing delivery scan remains **open**. An overdue flag is an operational cue to investigate, not proof of a late physical delivery.
- Closed dwell averages include only complete pairs, so they may underrepresent journeys with poor scan coverage. Show the sample count alongside the average in Power BI.
- This prototype models one hub visit per parcel and earliest qualifying events, not multi-hub transfer chains or replayed corrections. With carrier data, use an immutable scan ID, UTC normalization, a hub-visit key and explicit ingestion timestamps; retain raw events for audit.
- SQLite + a static report are easy to reproduce. The browser filters a small snapshot client-side; a larger rollout would materialize facts on a schedule and filter server-side.

## Review notes

The initial implementation was AI-assisted and is intended for Alex to review, run and extend before presenting it as portfolio work. Suggested walkthrough: trace a duplicate scan through `metrics.sql`, then explain why the overdue queue and dwell chart use different evidence. The Power BI recipe is provided as source and has not been rendered in Power BI Desktop here.
