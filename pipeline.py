"""Generate a reproducible synthetic operations report; Python standard library only."""
import argparse
import csv
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import sqlite3

HERE = Path(__file__).resolve().parent
AS_OF = "2026-12-08T12:00:00Z"
HUBS = ("Cape Town", "Gqeberha", "Johannesburg", "Durban")


def at(offset):
    return (datetime.fromisoformat(AS_OF.replace("Z", "+00:00")) +
            timedelta(hours=offset)).isoformat(timespec="seconds").replace("+00:00", "Z")


def generate(seed=42, count=160):
    rng = random.Random(seed)
    parcels, scans = [], []
    for idx in range(1, count + 1):
        parcel = f"OP-{idx:04d}"
        hub = HUBS[(idx - 1) % len(HUBS)]
        dispatched = -rng.randint(8, 125)
        due = dispatched + rng.choice((28, 40, 54))
        parcels.append((parcel, hub, at(dispatched), at(due)))
        arrival = dispatched + rng.randint(2, 15)
        departure = arrival + rng.randint(2, 42)
        delivery = departure + rng.randint(2, 28)
        for kind, hour, omit in (("dispatched", dispatched, False),
                                  ("arrived", arrival, idx % 19 == 0),
                                  ("departed", departure, idx % 13 == 0),
                                  ("delivered", delivery, idx % 9 == 0)):
            if hour > 0 or omit:
                continue
            row = (parcel, hub, kind, at(hour))
            scans.append(row)
            if idx % 11 == 0 and kind in ("arrived", "departed"):
                scans.append(row)
    rng.shuffle(scans)
    return parcels, [(*row, line) for line, row in enumerate(scans, start=1)]


def analyze(parcels, scans, as_of=AS_OF):
    parsed = datetime.fromisoformat(as_of.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() != timedelta(0):
        raise ValueError("The snapshot timestamp must be UTC.")
    as_of = parsed.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
          CREATE TABLE parcels(id TEXT PRIMARY KEY, hub TEXT NOT NULL, dispatched_at TEXT NOT NULL, due_at TEXT NOT NULL);
          CREATE TABLE scans(parcel_id TEXT NOT NULL, hub TEXT NOT NULL, event TEXT NOT NULL, event_at TEXT NOT NULL,
                             input_order INTEGER PRIMARY KEY);
          CREATE TABLE config(as_of TEXT NOT NULL);
        """)
        db.executemany("INSERT INTO parcels VALUES(?,?,?,?)", parcels)
        db.executemany("INSERT INTO scans VALUES(?,?,?,?,?)", scans)
        db.execute("INSERT INTO config VALUES(?)", (as_of,))
        db.executescript((HERE / "metrics.sql").read_text(encoding="utf-8"))
        rows = [dict(row) for row in db.execute("SELECT * FROM parcel_metrics ORDER BY parcel_id")]
        hubs = [dict(row) for row in db.execute("SELECT * FROM hub_metrics ORDER BY hub")]
        quality = dict(db.execute("SELECT * FROM data_quality").fetchone())
    return {"as_of": as_of, "quality": quality, "parcels": rows, "hubs": hubs}


PARCEL_FIELDS = ("parcel_id", "hub", "dispatched_at", "due_at", "last_event", "last_scan_at",
                 "delivered_at", "status", "dwell_hours", "observed_open_dwell_hours", "scan_gap")


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build(output, seed=42, count=160):
    parcels, scans = generate(seed, count)
    report = analyze(parcels, scans)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "parcel_metrics.csv", PARCEL_FIELDS, report["parcels"])
    write_csv(output / "raw_scans.csv", ("parcel_id", "hub", "event", "event_at", "input_order"),
              (dict(zip(("parcel_id", "hub", "event", "event_at", "input_order"), row)) for row in scans))
    (output / "snapshot.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (output / "index.html").write_text((HERE / "dashboard.html").read_text(encoding="utf-8"),
                                      encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=HERE / "build")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--count", type=int, default=160)
    args = parser.parse_args()
    if not 1 <= args.count <= 10000:
        parser.error("--count must be between 1 and 10000")
    build(args.output, args.seed, args.count)
    print(f"Built {args.count} synthetic parcel records and dashboard in {args.output}")
