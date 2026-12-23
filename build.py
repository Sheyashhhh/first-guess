"""raw versions -> bitemporal table -> how wrong is the first answer, and when does it settle?"""
import gzip, json, os
from pathlib import Path
import duckdb, numpy as np

HERE = Path(__file__).parent
DATA = Path(os.environ.get("QUAKE_DATA", HERE / "data"))

CHECKS = {
    "one open row per earthquake": "SELECT count(*) FROM (SELECT event_id FROM dim_estimate WHERE known_to = TIMESTAMPTZ '9999-12-31' GROUP BY 1 HAVING count(*) <> 1)",
    "no gaps or overlaps in what was believed": "SELECT count(*) FROM (SELECT known_to, lead(known_from) OVER (PARTITION BY event_id ORDER BY version) AS nxt FROM dim_estimate) WHERE nxt IS NOT NULL AND nxt <> known_to",
    "nothing was known before it happened": "SELECT count(*) FROM dim_estimate WHERE known_from < event_at",
    "every row lasted some time": "SELECT count(*) FROM dim_estimate WHERE known_to <= known_from",
    "magnitudes are possible": "SELECT count(*) FROM dim_estimate WHERE mag NOT BETWEEN 2 AND 10",
}


def build(ndjson, db=":memory:"):
    con = duckdb.connect(db)
    con.execute("SET TimeZone = 'UTC'")
    con.execute(f"CREATE OR REPLACE TABLE raw_events AS SELECT * FROM read_json('{Path(ndjson).as_posix()}', format = 'newline_delimited', maximum_object_size = 60000000, sample_size = -1)")
    con.execute((HERE / "model.sql").read_text())
    return con


def main():
    nd = DATA / "events.ndjson"
    with open(nd, "wb") as out:
        for f in sorted((DATA / "raw").glob("*.json.gz")):
            out.write(gzip.decompress(f.read_bytes()) + b"\n")
    con = build(nd, str(DATA / "quakes.duckdb"))
    bad = {k: con.execute(q).fetchone()[0] for k, q in CHECKS.items()}
    print(bad)
    if any(bad.values()):
        raise SystemExit("contract broken, nothing published")
    q = lambda s: con.execute(s).df().to_dict("records")
    res = {"events": con.execute("SELECT count(*) FROM raw_events").fetchone()[0], "versions": con.execute("SELECT count(*) FROM stg_versions").fetchone()[0],
           "tracked": con.execute("SELECT count(DISTINCT event_id) FROM dim_estimate").fetchone()[0], "rows": con.execute("SELECT count(*) FROM dim_estimate").fetchone()[0],
           "settle": q("""SELECT mins, count(b.mag) AS known, count(*) AS events, avg(abs(b.mag - l.mag)) AS mean_error, quantile_cont(abs(b.mag - l.mag), 0.9) AS p90_error,
                             avg((round(abs(b.mag - l.mag), 2) >= 0.3)::INT) AS off_by_3, avg(b.mag - l.mag) AS bias
                          FROM belief b JOIN dim_estimate l ON l.event_id = b.event_id AND l.known_to = TIMESTAMPTZ '9999-12-31' GROUP BY 1 ORDER BY 1"""),
           "first": q("""SELECT count(*) AS n, median(date_diff('second', f.event_at, f.known_from)) / 60 AS median_minutes, avg((f.mag > l.mag)::INT) AS too_big, avg((f.mag < l.mag)::INT) AS too_small,
                            avg((round(abs(f.mag - l.mag), 2) >= 0.3)::INT) AS off_by_3 FROM dim_estimate f JOIN dim_estimate l USING (event_id) WHERE f.version = 1 AND l.known_to = TIMESTAMPTZ '9999-12-31'""")[0],
           "biggest": q("""SELECT l.place, l.event_at::DATE::VARCHAR AS day, f.mag AS first_mag, l.mag AS last_mag, l.version AS versions,
                                  round(date_diff('second', f.event_at, f.known_from) / 60.0) AS first_minutes
                           FROM dim_estimate f JOIN dim_estimate l USING (event_id)
                           WHERE f.version = 1 AND l.known_to = TIMESTAMPTZ '9999-12-31' ORDER BY abs(l.mag - f.mag) DESC LIMIT 8"""),
           "points": [[round(float(x), 2) for x in r] for r in con.execute("""SELECT l.lon, l.lat, f.mag, l.mag FROM dim_estimate f JOIN dim_estimate l USING (event_id) WHERE f.version = 1 AND l.known_to = TIMESTAMPTZ '9999-12-31' ORDER BY l.event_at""").fetchall()]}
    (HERE / "results/results.json").write_text(json.dumps(res, default=str))
    res.pop("points"); print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()
