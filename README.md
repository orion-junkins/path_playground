# 2DPT

A toy 2D path tracer for teaching the basics of path tracing and appearance modeling for physically based rendering. Because the world is two-dimensional, the rendered "image" is just a 1D histogram.

It is meant to support an undergraduate computer graphics course. It starts small, and features are added incrementally. Right now it loads and displays scenes. There is no renderer yet.

## Design principle

The core conceptual code (the path tracing loop, BRDF definitions, and so on) stays isolated from the boilerplate (visualization, GUI, optimizations), so that students can read the ideas without wading through the plumbing.

- `pt2d/core/` is the code to read. For now it holds `scene.py`, which says what a scene is.
- `pt2d/app/` is boilerplate: reading scene files, the window, and all drawing.
- `scenes/` holds the scene files.
- `tools/` holds helper scripts.

## Run it

You need Python 3.11 or newer.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python main.py
.venv/bin/python main.py scenes/04_crowded.toml
```

On Windows, use `py -m venv .venv` and `.venv\Scripts\` in place of `.venv/bin/`.

The menu at the top of the side panel switches between the scenes in the same folder. **Reload** reads the current file again after you edit it.

## Scene files

A scene is a [TOML](https://toml.io) file. The world is a unit square: x runs left to right and y runs bottom to top, both from 0 to 1. Angles are in degrees, counterclockwise.

Everything has a default, so this is a complete scene:

```toml
[[objects]]
position = [0.6, 0.45]
color = [0.90, 0.42, 0.36]
```

These are all the settings, shown with their default values:

```toml
name = "..."                  # the file name if left out
description = ""

[camera]
position = [0.06, 0.5]
direction = 0                 # 0 looks right, 90 looks up
fov = 70                      # full angle of view
pixels = 64

[[objects]]                   # repeat for each triangle
position = [0.5, 0.5]         # center
size = 0.1                    # distance from the center to each corner
rotation = 0                  # 0 points up
color = [0.8, 0.8, 0.8]       # red, green, blue, each 0 to 1
specularity = 0               # 0 is diffuse, 1 is a mirror

[[lights]]                    # repeat for each light
position = [0.55, 0.96]       # center
direction = -90               # the way it faces; -90 is down
width = 0.3
color = [1.0, 0.95, 0.85]
intensity = 1
```

A file with no `[[lights]]` gets that one default light. For a triangle that isn't equilateral, give its corners in place of `position`, `size` and `rotation`:

```toml
[[objects]]
vertices = [[0.4, 0.2], [0.8, 0.3], [0.5, 0.6]]
```

To make a new random scene:

```bash
.venv/bin/python tools/random_scene.py scenes/my_scene.toml --count 8 --seed 3
```
