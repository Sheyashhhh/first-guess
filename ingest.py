"""Pull every published version of every M6+ earthquake since 2015 from USGS ComCat.

ComCat normally shows only the latest answer. `includesuperseded` returns the ones it replaced.
Each event is one gzip file. A finished file is never fetched again.
"""
import gzip, json, os, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import requests

API = "https://earthquake.usgs.gov/fdsnws/event/1/query"
RAW = Path(os.environ.get("QUAKE_DATA", Path(__file__).parent / "data")) / "raw"
START, END, MIN_MAG = "2015-01-01", "2026-12-01", 6
KEEP = ("magnitude", "magnitude-type", "depth", "latitude", "longitude", "eventtime",
        "review-status", "evaluation-status", "num-stations-used", "version")


def get(**params):
    for attempt in range(12):
        try:
            r = requests.get(API, params=dict(format="geojson", **params), timeout=90)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 429:  # over the public rate limit: wait as told, then carry on
                time.sleep(int(r.headers.get("Retry-After", 30)))
                continue
            print("retry", params.get("eventid"), r.status_code, flush=True)
        except (requests.RequestException, ValueError) as e:
            print("retry", params.get("eventid"), type(e).__name__, flush=True)
        time.sleep(min(2 ** attempt, 60))
    raise RuntimeError(f"gave up on {params}")


def fetch(event_id):
    out = RAW / f"{event_id}.json.gz"
    if out.exists():
        return
    d = get(eventid=event_id, includesuperseded="true")
    products = d["properties"]["products"]
    slim = {"id": event_id, "time": d["properties"]["time"], "place": d["properties"]["place"],
            "final_mag": d["properties"]["mag"], "tsunami": d["properties"]["tsunami"], "alert": d["properties"]["alert"],
            "versions": [{"kind": k, "source": p["source"], "code": p["code"], "published_at": p["updateTime"], "status": p["status"],
                          **{f: p["properties"].get(f) for f in KEEP}} for k in ("origin", "moment-tensor") for p in products.get(k, [])]}
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(gzip.compress(json.dumps(slim).encode()))
    tmp.replace(out)


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    ids = [f["id"] for f in get(starttime=START, endtime=END, minmagnitude=MIN_MAG)["features"]]
    print(len(ids), "events", flush=True)
    with ThreadPoolExecutor(2) as ex:
        for n, _ in enumerate(ex.map(fetch, ids), 1):
            if n % 200 == 0:
                print(n, "done", flush=True)
