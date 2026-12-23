"""Draws chart.png from results/results.json. Every dot is one earthquake."""
import json, math
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).parent
INK, RED, PAPER = "#141214", "#d3160f", "#ffcf1f"
WIDE, STEP = 6, .147                                           # dots across each column, and their spacing
plt.rcParams.update({"font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "text.color": INK})

data = json.loads((HERE / "results/results.json").read_text(encoding="utf8"))
first = data["first"]
columns = defaultdict(list)                                    # 0 = spot on, -1 = too low by up to 0.1, 2 = too high by 0.1 to 0.2 ...
for _, _, guess, now in data["points"]:
    miss = round(guess - now, 2)
    columns[int(math.copysign(math.ceil(round(abs(miss) * 10, 6)), miss)) if miss else 0].append(miss)

fig = plt.figure(figsize=(12, 7.6), facecolor=PAPER)
fig.text(.05, .885, "The first number is more often too low than too high", size=32, weight="bold")
fig.text(.05, .823, f"First published magnitude against the latest one. Each dot is one of {first['n']:,} earthquakes", size=19)

ax = fig.add_axes([.05, .13, .9, .66])
xs, ys, colours = [], [], []
for c, misses in columns.items():
    for i, miss in enumerate(sorted(misses, key=abs)):
        xs.append(c + (i % WIDE - (WIDE - 1) / 2) * STEP)
        ys.append(i // WIDE)
        colours.append(RED if abs(miss) >= .3 else INK)
ax.scatter(xs, ys, s=12, c=colours, linewidth=0)
low, high = min(columns), max(columns)
ax.set_xlim(low - .6, high + 4.2)
ax.set_ylim(-1, 90)
ax.set_axis_off()

for tick in (-15, -10, -5, 5):
    ax.text(tick, -2.5, f"{abs(tick) / 10:.1f}", size=17, ha="center", va="top")
ax.text(0, -2.5, "0", size=17, ha="center", va="top")
ax.text(-10, -8, "too low by", size=17, ha="center", va="top")
ax.text(5, -8, "too high by", size=17, ha="center", va="top")
same = len(columns[0]) / first["n"]
ax.text(-2.2, 62, f"{first['too_small']:.0%}", size=40, weight="bold", ha="right")
ax.text(-2.2, 56, "too low", size=20, ha="right")
ax.text(0, 83, f"{same:.0%} spot on", size=20, weight="bold", ha="center")
ax.text(2.2, 62, f"{first['too_big']:.0%}", size=40, weight="bold")
ax.text(2.2, 56, "too high", size=20)
worst = data["biggest"][0]
ax.text(low - .45, 4, f"Peru, {worst['day'][:4]}: first {worst['first_mag']}, now {worst['last_mag']}", size=17)
ax.scatter(low - .3, 17, s=60, color=RED)
ax.text(low + .1, 17, f"off by 0.3 or more ({first['off_by_3']:.0%})", size=17, va="center_baseline")

fig.savefig(HERE / "chart.png", dpi=200)
