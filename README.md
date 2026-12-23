# First Guess

**When a big earthquake hits, how wrong is the first magnitude, and how long until it settles?**

![Dot chart of 1,612 earthquakes, comparing the first published magnitude with the latest one. 44% were too low, 30% were spot on and 26% were too high. 8% were off by 0.3 or more. The biggest miss was in Peru in 2015: first 5.9, now 7.65.](chart.png)

Earthquake catalogues overwrite themselves. Ask today about the 29 July 2025 Kamchatka earthquake and you get 8.8. Nineteen minutes after the shaking, the published answer was 8.0. This project keeps both, in a warehouse with two clocks: when the ground moved, and when we believed what.

## What it found

1,612 earthquakes of magnitude 6 and above, January 2015 to November 2026, 11,457 published versions.

| Minutes after the shaking | Events with an answer | Average error | Off by 0.3 or more |
|---:|---:|---:|---:|
| 20 | 1,319 | 0.084 | 6.7% |
| 60 | 1,588 | 0.073 | 5.0% |
| 1,440 (a day) | 1,597 | 0.048 | 1.9% |

- The first answer arrives after 18 minutes (median).
- It is more often too small (44%) than too big (26%).

"Error" means distance from the latest published value, which is itself an estimate.

## How it works

- **Ingest** (`ingest.py`): pulls every superseded version from the USGS. Restartable, obeys the rate limit, never fetches a finished event twice.
- **Model** (`model.sql`): an append-only history with `known_from` and `known_to`. A republished but unchanged answer is not a revision. A rival agency's answer is not a revision either.
- **Time travel**: `belief` uses an `ASOF JOIN` to answer "what did we think N minutes in?"
- **Contract** (`build.py`): five checks, such as "no gaps or overlaps in what was believed". Any failure stops the build.

## Run it

    pip install -r requirements.txt
    python ingest.py     # about 30 minutes, limited by the USGS service
    python build.py      # seconds
    python chart.py      # redraws the picture
    python -m pytest tests

## Limits

Follows the US national centre only. The catalogue lists whatever shook the ground at M6+, including North Korea's 2017 nuclear test. Data: USGS ComCat, public domain.
