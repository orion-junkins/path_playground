"""Boilerplate: write a scene of random, non-overlapping triangles.

    python tools/random_scene.py scenes/my_scene.toml --count 8 --seed 3
"""

import argparse
import json
import random
import sys
from pathlib import Path

PALETTE = [
    [0.90, 0.42, 0.36],
    [0.95, 0.71, 0.33],
    [0.42, 0.72, 0.55],
    [0.36, 0.60, 0.87],
    [0.65, 0.51, 0.86],
    [0.89, 0.57, 0.71],
    [0.84, 0.84, 0.80],
]

parser = argparse.ArgumentParser(description="Write a random scene file.")
parser.add_argument("output", type=Path)
parser.add_argument("--count", type=int, default=6)
parser.add_argument("--seed", type=int, default=0)
parser.add_argument("--min-size", type=float, default=0.05)
parser.add_argument("--max-size", type=float, default=0.13)
parser.add_argument("--specularity", type=float, nargs=2, default=[0.0, 0.9], metavar=("LOW", "HIGH"))
parser.add_argument("--name", default="Random triangles")
parser.add_argument("--description", default="")
args = parser.parse_args()
if args.output.exists():
    sys.exit(f"{args.output} already exists. Pick another name or delete it first.")

rng = random.Random(args.seed)
placed = []  # (x, y, size)
for _ in range(20000):
    if len(placed) == args.count:
        break
    size = rng.uniform(args.min_size, args.max_size)
    # Stay clear of the camera on the left and the light along the top.
    x = rng.uniform(0.24 + size, 0.97 - size)
    y = rng.uniform(0.04 + size, 0.87 - size)
    if all((x - a) ** 2 + (y - b) ** 2 > (size + s + 0.02) ** 2 for a, b, s in placed):
        placed.append((x, y, size))
else:
    sys.exit("Could not fit that many triangles. Try fewer, or a smaller --max-size.")

colors = rng.sample(PALETTE, len(PALETTE))
lines = [f"name = {json.dumps(args.name)}"]
if args.description:
    lines.append(f"description = {json.dumps(args.description)}")
for i, (x, y, size) in enumerate(placed):
    lines += [
        "",
        "[[objects]]",
        f"position = [{x:.2f}, {y:.2f}]",
        f"size = {size:.3f}",
        f"rotation = {rng.randrange(0, 120)}",
        f"color = {colors[i % len(colors)]}",
        f"specularity = {rng.uniform(*args.specularity):.2f}",
    ]
args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"Wrote {args.output}")
