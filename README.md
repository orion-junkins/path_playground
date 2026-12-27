# 2DPT

A small 2D path tracer for teaching the basics of path tracing and appearance modeling in an undergraduate computer graphics course.

The world is flat, so the camera sees a single row of pixels instead of a picture. That keeps the ideas of a real renderer (rays, BRDFs, Monte Carlo sampling, Russian roulette) while everything stays small enough to draw on one screen and read in one sitting.

## Quick start

You need [Python](https://www.python.org/downloads/) 3.11 to 3.14, and git. No particular graphics card is needed.

**macOS**

```bash
git clone https://github.com/orion-junkins/path_playground.git
cd path_playground
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

**Windows** (PowerShell)

```powershell
git clone https://github.com/orion-junkins/path_playground.git
cd path_playground
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

The commands in the rest of this page are for macOS. On Windows, replace `.venv/bin/python` with `.venv\Scripts\python`.

You can also choose what to open:

```bash
.venv/bin/python main.py scenes/04_crowded.toml --algorithm ambient_occlusion
```

## What you see

- **The square on the left** is the whole scene: the camera on the left with its field of view, the area light at the top, and the triangles. A brighter outline means a shinier triangle.
- **Scene** and **Algorithm** choose what to render and how. Each entry is a file: scenes are in `scenes/`, and algorithms are in `core/algorithms/`.
- **Mode** changes what the scene view shows. For now there is only the plain view.
- **Sample all over each pixel** averages everything a pixel covers, which softens edges. Turn it off to send every ray through the exact center of its pixel.
- **Rendered image** is the row of pixels the camera sees, drawn as a strip. Its left end is the top of the camera's view. It starts noisy and sharpens as samples add up. Click on it to select a pixel.
- **The two boxes below** each show a panel that you choose from their menus. *Materials* lists the color and specularity of each triangle.
- **Play** and the slider beside it appear when the scene moves. The space bar also plays and pauses. Each moment keeps its own image, so the picture sharpens as the motion repeats.
- **Reload** reads the scene and algorithm files again, so you can edit either one and see the result without restarting. If an algorithm has a mistake, the error and its line number appear above the image.

## How the code is organized

There are two main folders, and the split is deliberate.

**`core/` is for students to read.** It holds the ideas, with as little else as possible.

| File | What it covers |
| --- | --- |
| `core/algorithms/ambient_occlusion.py` | The simplest renderer: how open is the space around each point? |
| `core/algorithms/path_tracer.py` | A basic path tracer with Russian roulette |
| `core/brdf.py` | How light bounces: cosine sampling, mirrors, and the BRDF weight |
| `core/scene.py` | What a scene is: materials, triangles, camera, lights |
| `core/rays.py` | What a ray is, and what is known when it hits something |
| `core/image.py` | How random samples become an image |

**`engine/` is the nitty gritty** of how this particular 2D engine works: ray intersection, color conversion, reading scene files, running the render in the background, and the window. Nobody needs it to understand the renderers. To add a visualization, put a new file in `engine/gui/panels/` (a box under the image) or `engine/gui/modes/` (something drawn over the scene). The `__init__.py` in each folder says how.

The other folders are `scenes/` (scene files), `tests/` and `tools/` (a random scene generator).

A good reading order is `ambient_occlusion.py`, then `path_tracer.py`, then `brdf.py`.

## The two algorithms

**Ambient occlusion** sends one random ray from each visible point and counts how often something is close by. It ignores lights and materials. Gaps come out dark and open surfaces come out white.

**Path tracer** follows light backwards from the camera, bouncing at random until it reaches a light or leaves the scene. Russian roulette ends weak paths early without changing the average.

Some things to know before showing it to a class:

- The path tracer only finds the light by chance. It does not aim rays at lights (next event estimation), so it is noisy for the first few seconds.
- Empty space is black, and there are no walls. Surfaces that face away from the light are dark unless light bounces onto them. `05_mirrors.toml` is nearly black, because most of its mirrors reflect empty space.
- A 2D world changes some constants from the textbook. A diffuse BRDF is `albedo / 2` rather than `albedo / pi`, and light from a small source falls off with distance rather than distance squared. `core/brdf.py` explains the first.
- Materials have only a color and a specularity for now. Specularity blends between a diffuse surface and a perfect mirror. There are no glossy reflections yet.

## Add an algorithm

Put a new Python file in `core/algorithms/`. It appears in the Algorithm menu after a restart or **Reload**. It needs one function:

```python
import numpy as np


def radiance(scene, ray, rng):
    """One random sample of the light that arrives along a camera ray."""
    hit = scene.intersect(ray)
    if hit is None or hit.material is None:  # nothing, or a light
        return np.zeros(3)
    return hit.material.albedo
```

It returns red, green and blue. `rng` is a NumPy random generator. The engine calls the function many times for each pixel and averages the results. Files whose names start with `_` are left out of the menu.

## Add a scene

A scene is a [TOML](https://toml.io) file in `scenes/`. The world is a square: x runs left to right and y runs bottom to top, both from 0 to 1. Angles are in degrees, counterclockwise.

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
color = [0.8, 0.8, 0.8]       # red, green, blue as on screen, each 0 to 1
specularity = 0               # 0 is diffuse, 1 is a mirror

[[lights]]                    # repeat for each light
position = [0.55, 0.96]       # center
direction = -90               # the way it faces; -90 is down
width = 0.3
color = [1.0, 0.95, 0.85]
intensity = 6
```

A file with no `[[lights]]` gets that one default light. For a triangle that isn't equilateral, give its corners in place of `position`, `size` and `rotation`:

```toml
[[objects]]
vertices = [[0.4, 0.2], [0.8, 0.3], [0.5, 0.6]]
```

To make an object move, give it an `end` with the settings that change. It goes from its start to its end and back again. Any setting of an object can change, including its color and specularity:

```toml
duration = 4                  # seconds from start to end

[[objects]]
position = [0.7, 0.2]
rotation = 0
end = { position = [0.7, 0.8], rotation = 90 }
```

`06_moving.toml` and `07_turning_mirror.toml` are examples.

To make a new random scene:

```bash
.venv/bin/python tools/random_scene.py scenes/my_scene.toml --count 8 --seed 3
```

## Tests

```bash
.venv/bin/python -m unittest discover tests
```

These compare the renderers with exact answers for simple scenes, and check that Russian roulette does not change the average.

## Status

This is an early version. It has been run on one Apple Silicon Mac with Python 3.13. It has **not been tested on Windows**, or on an Intel Mac. The GUI library, [Dear PyGui](https://pypi.org/project/dearpygui/), offers ready-made installs for Windows and for Apple Silicon Macs on macOS 13 or newer, but none for Intel Macs, so an Intel Mac will probably not work.

[ROADMAP.md](ROADMAP.md) lists what is planned, in order.
