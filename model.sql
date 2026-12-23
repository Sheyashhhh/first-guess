-- Two clocks. `event_at` is when the ground moved. `known_from` / `known_to` is when the catalogue believed this row.
-- Nothing is updated in place: a revision closes the old row and opens a new one.
CREATE OR REPLACE TABLE stg_versions AS
SELECT id AS event_id, to_timestamp(e.time / 1000.0) AS event_at, place, final_mag,
       v.kind AS kind, v.source AS source, v.code AS code, to_timestamp(v.published_at / 1000.0) AS published_at,
       v.status AS status, TRY_CAST(v.magnitude AS DOUBLE) AS mag, v."magnitude-type" AS mag_type,
       TRY_CAST(v.depth AS DOUBLE) AS depth, TRY_CAST(v.latitude AS DOUBLE) AS lat, TRY_CAST(v.longitude AS DOUBLE) AS lon,
       v."review-status" AS review
FROM raw_events e, UNNEST(e.versions) AS u(v)
WHERE v.kind = 'origin' AND upper(v.status) <> 'DELETE' AND TRY_CAST(v.magnitude AS DOUBLE) IS NOT NULL;

-- Follow the US national centre only. Other agencies publish rival answers, which are opinions, not revisions.
CREATE OR REPLACE TABLE dim_estimate AS
WITH one AS (
  SELECT * FROM stg_versions WHERE source = 'us' AND published_at >= event_at
  QUALIFY row_number() OVER (PARTITION BY event_id, published_at ORDER BY code) = 1
), changed AS (  -- republished with nothing different is not a revision
  SELECT * FROM one QUALIFY (mag, mag_type, round(depth, 1), round(lat, 2), round(lon, 2))
    IS DISTINCT FROM lag((mag, mag_type, round(depth, 1), round(lat, 2), round(lon, 2))) OVER (PARTITION BY event_id ORDER BY published_at)
)
SELECT event_id, event_at, place, mag, mag_type, depth, lat, lon, review,
       row_number() OVER w AS version, published_at AS known_from,
       coalesce(lead(published_at) OVER w, TIMESTAMPTZ '9999-12-31') AS known_to
FROM changed WINDOW w AS (PARTITION BY event_id ORDER BY published_at);

-- "What did we believe `mins` minutes after the shaking?" An as-of join, not a self-join on max().
CREATE OR REPLACE TABLE belief AS
SELECT q.event_id, q.mins, d.mag, d.depth, d.version
FROM (SELECT DISTINCT event_id, event_at, mins, event_at + to_minutes(mins::BIGINT) AS asked_at
      FROM dim_estimate, UNNEST([15, 20, 30, 45, 60, 120, 360, 1440, 10080, 86400]) AS t(mins)) q
ASOF LEFT JOIN dim_estimate d ON d.event_id = q.event_id AND q.asked_at >= d.known_from;
