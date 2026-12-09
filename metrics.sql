-- Input timestamps are canonical UTC text. Ignore arrivals received after the reporting cutoff.
CREATE VIEW eligible AS
SELECT s.* FROM scans s
JOIN parcels p ON p.id = s.parcel_id AND p.hub = s.hub
WHERE s.event_at >= p.dispatched_at AND s.event_at <= (SELECT as_of FROM config)
  AND s.event IN ('dispatched', 'arrived', 'departed', 'delivered');

CREATE VIEW clean AS
SELECT parcel_id, hub, event, event_at, min(input_order) AS input_order
FROM eligible GROUP BY parcel_id, hub, event, event_at;

CREATE VIEW parcel_metrics AS
WITH events AS (
  SELECT parcel_id,
         min(CASE WHEN event = 'arrived' THEN event_at END) AS arrival,
         min(CASE WHEN event = 'departed' THEN event_at END) AS departure,
         min(CASE WHEN event = 'delivered' THEN event_at END) AS delivery
  FROM clean GROUP BY parcel_id
), latest AS (
  SELECT *, row_number() OVER (PARTITION BY parcel_id ORDER BY event_at DESC,
    CASE event WHEN 'delivered' THEN 4 WHEN 'departed' THEN 3 WHEN 'arrived' THEN 2 ELSE 1 END DESC) AS rn
  FROM clean
)
SELECT p.id AS parcel_id, p.hub, p.dispatched_at, p.due_at,
       coalesce(l.event, 'no scan') AS last_event, l.event_at AS last_scan_at,
       e.delivery AS delivered_at,
       CASE WHEN e.delivery IS NOT NULL THEN
          CASE WHEN e.delivery <= p.due_at THEN 'Delivered on time' ELSE 'Delivered late' END
         WHEN c.as_of > p.due_at THEN 'Overdue'
         ELSE 'Open within SLA' END AS status,
       CASE WHEN e.arrival IS NOT NULL AND e.departure >= e.arrival
              AND (e.delivery IS NULL OR e.departure <= e.delivery)
         THEN round((unixepoch(e.departure) - unixepoch(e.arrival)) / 3600.0, 2) END AS dwell_hours,
       CASE WHEN l.event = 'arrived' AND e.departure IS NULL THEN
         round((unixepoch(c.as_of) - unixepoch(e.arrival)) / 3600.0, 2)
       END AS observed_open_dwell_hours,
       CASE WHEN l.event IS NULL
         OR ((e.departure IS NOT NULL OR e.delivery IS NOT NULL) AND e.arrival IS NULL)
         OR (e.delivery IS NOT NULL AND e.departure IS NULL)
         OR e.departure < e.arrival OR e.delivery < coalesce(e.departure,e.arrival)
         THEN 1 ELSE 0 END AS scan_gap
FROM parcels p CROSS JOIN config c
LEFT JOIN events e ON e.parcel_id = p.id
LEFT JOIN latest l ON l.parcel_id = p.id AND l.rn = 1
WHERE p.dispatched_at <= c.as_of;

CREATE VIEW hub_metrics AS
SELECT hub, count(*) AS parcels, sum(status = 'Overdue') AS overdue,
       sum(status = 'Delivered on time') AS delivered_on_time,
       count(delivered_at) AS delivered,
       round(avg(dwell_hours), 2) AS average_closed_dwell_hours,
       count(dwell_hours) AS complete_dwell_pairs, sum(scan_gap) AS scan_gaps
FROM parcel_metrics GROUP BY hub;

CREATE VIEW data_quality AS
WITH ingested AS (
  SELECT event_at, max(event_at) OVER (PARTITION BY parcel_id
         ORDER BY input_order ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS prior_high
  FROM clean
)
SELECT (SELECT count(*) FROM scans) AS raw_scan_rows,
       (SELECT count(*) FROM eligible)-(SELECT count(*) FROM clean) AS duplicate_rows_removed,
       (SELECT count(*) FROM scans)-(SELECT count(*) FROM eligible) AS excluded_rows,
       (SELECT count(*) FROM ingested WHERE event_at < prior_high) AS late_order_rows,
       (SELECT coalesce(sum(scan_gap),0) FROM parcel_metrics) AS parcels_with_scan_gaps;
