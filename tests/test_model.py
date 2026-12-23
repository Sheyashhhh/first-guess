"""One made-up earthquake whose whole history fits on a napkin."""
import json, sys
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build

T0, MIN = 1_700_000_000_000, 60_000


def version(minute, mag, source="us", status="UPDATE", **over):
    return {"kind": "origin", "source": source, "code": "x1", "published_at": T0 + minute * MIN, "status": status, "magnitude": str(mag), "magnitude-type": "mww",
            "depth": "10", "latitude": "1", "longitude": "2", "eventtime": "", "review-status": "reviewed", "evaluation-status": None, "num-stations-used": None, "version": None, **over}


@pytest.fixture
def con(tmp_path):
    quake = {"id": "x1", "time": T0, "place": "Testland", "final_mag": 7.1, "tsunami": 0, "alert": None, "versions": [
        version(12, 6.5), version(40, 6.9), version(50, 6.9),  # 50 repeats 40: not a revision
        version(45, 7.8, source="at"),                         # another agency: a rival, not a revision
        version(300, 9.9, status="DELETE"), version(2000, 7.1)]}
    f = tmp_path / "e.ndjson"
    f.write_text(json.dumps(quake) + "\n")
    return build.build(f)


def test_history_keeps_real_revisions_only(con):
    assert con.execute("SELECT mag FROM dim_estimate ORDER BY version").fetchall() == [(6.5,), (6.9,), (7.1,)]


@pytest.mark.parametrize("mins, mag", [(15, 6.5), (30, 6.5), (45, 6.9), (1440, 6.9), (10080, 7.1)])
def test_as_of_answers_what_was_known_then(con, mins, mag):
    assert con.execute("SELECT mag FROM belief WHERE mins = ?", [mins]).fetchone()[0] == mag


def test_contract_holds_and_notices_tampering(con):
    assert not any(con.execute(q).fetchone()[0] for q in build.CHECKS.values())
    con.execute("UPDATE dim_estimate SET known_to = known_to + INTERVAL 5 MINUTE WHERE version = 1")
    assert con.execute(build.CHECKS["no gaps or overlaps in what was believed"]).fetchone()[0] == 1


def test_a_miss_of_exactly_0_3_counts():
    """In floating point 6.6 - 6.3 is 0.2999..., which once left these out of "off by 0.3 or more"."""
    res = json.loads((build.HERE / "results/results.json").read_text())
    misses = [round(abs(first - now), 2) for _, _, first, now in res["points"]]
    assert res["first"]["off_by_3"] == pytest.approx(sum(m >= 0.3 for m in misses) / len(misses))
