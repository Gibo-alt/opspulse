# Recreate the report in Power BI Desktop

This is a reproducible manual report recipe, not a pre-built PBIX/PBIP or a published report. The browser dashboard does not require Power BI.

1. From the root, run `python pipeline.py`. In Power BI Desktop, **Get data → Text/CSV** and select `build/parcel_metrics.csv`.
2. Name the query `Parcel Metrics`. Assign **Text** to `parcel_id`, `hub`, `status`, and `last_event`; **Date/Time/Timezone** to the four timestamp fields (`dispatched_at`, `due_at`, `last_scan_at`, `delivered_at`); **Decimal Number** to `dwell_hours`, `observed_open_dwell_hours`; and **Whole Number** to `scan_gap`. Do not replace blank delivery timestamps or dwell values with zero.
3. Close & Apply. The table is a one-row-per-parcel fact table for a single UTC snapshot. It needs no relationships for this report.
4. Create each measure below separately using **New measure**. Format the on-time rate as a percentage.
5. Add cards for parcels, open overdue, on-time rate, and average closed dwell. Add a clustered bar chart with hub on the axis and open overdue as the value. Add hub/status slicers and a parcel detail table with last scan, status, closed dwell, observed open dwell and scan gap; sort overdue parcels by earliest due date. This mirrors the browser workflow. The source browser's quality panel reads global totals directly from `snapshot.json`; it is not part of this Power BI model.
6. Compare with the unfiltered browser dashboard for the same CSV build. For example, the default dataset has 160 parcels; Power BI's **Open overdue** and **Closed dwell sample** should match sums of the corresponding Boolean/value counts in the CSV. Spot-check a hub after filtering.

```dax
Parcels = COUNTROWS('Parcel Metrics')
Open overdue = COALESCE(CALCULATE([Parcels], KEEPFILTERS('Parcel Metrics'[status] = "Overdue")), 0)
Delivered on time = COALESCE(CALCULATE([Parcels], KEEPFILTERS('Parcel Metrics'[status] = "Delivered on time")), 0)
Delivered = COUNT('Parcel Metrics'[delivered_at])
On-time rate = DIVIDE([Delivered on time], [Delivered])
Average closed dwell (hours) = AVERAGE('Parcel Metrics'[dwell_hours])
Closed dwell sample = COUNT('Parcel Metrics'[dwell_hours])
Parcels with scan gaps = SUM('Parcel Metrics'[scan_gap])
```

To refresh a new sample, run the same pipeline with a different `--seed` and replace the generated CSV at the existing path before **Refresh**. This is still a synthetic sample at the fixed report cutoff, not a stream of live scans.
