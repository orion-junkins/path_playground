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
- **Mode** changes what the scene view shows. *Render* is the plain view. *Single ray* and *All rays* are described under [Follow the rays](#follow-the-rays), *Rasterize* under [Rasterization](#rasterization), and the others under [Visualizations](#visualizations).
- **Sample all over each pixel** averages everything a pixel covers, which softens edges. Turn it off to send every ray through the exact center of its pixel.
- **Rendered image** is the row of pixels the camera sees, drawn as a strip. Its left end is the top of the camera's view. It starts noisy and sharpens as samples add up. Click on it to select a pixel.
- **The two boxes below** each show a panel that you choose from their menus. *Materials* lists the color and specularity of each triangle. The others are described under [Visualizations](#visualizations).
- **Play** and the slider beside it appear when the scene moves. The space bar also plays and pauses. Each moment keeps its own image, so the picture sharpens as the motion repeats.
- **Reload** reads the scene and algorithm files again, so you can edit either one and see the result without restarting. If an algorithm has a mistake, the error and its line number appear above the image.

## How the code is organized

There are two main folders, and the split is deliberate.

**`core/` is for students to read.** It holds the ideas, with as little else as possible.

| File | What it covers |
| --- | --- |
| `core/algorithms/ambient_occlusion.py` | The simplest renderer: how open is the space around each point? |
| `core/algorithms/path_tracer.py` | A basic path tracer with Russian roulette |
| `core/algorithms/path_tracer_1_...` to `6_...` | The same path tracer with one idea changed in each, to reduce noise |
| `core/rasterizer.py` | The other classic way to make an image: rasterization with a depth buffer |
| `core/brdf.py` | How light bounces: cosine sampling, mirrors, and the BRDF weight |
| `core/scene.py` | What a scene is: materials, triangles, camera, lights, and how to aim at a light |
| `core/rays.py` | What a ray is, and what is known when it hits something |
| `core/image.py` | How random samples become an image |

**`engine/` is the nitty gritty** of how this particular 2D engine works: ray intersection, color conversion, reading scene files, running the render in the background, and the window. Nobody needs it to understand the renderers. To add a visualization, put a new file in `engine/gui/panels/` (a box under the image) or `engine/gui/modes/` (something drawn over the scene). The `__init__.py` in each folder says how.

The other folders are `scenes/` (scene files), `tests/` and `tools/` (a random scene generator).

A good reading order is `ambient_occlusion.py`, then `path_tracer.py`, then `brdf.py`, then the numbered path tracers in order. `rasterizer.py` stands on its own, and can come first or last.

## The algorithms

**Ambient occlusion** sends one random ray from each visible point and counts how often something is close by. It ignores lights and materials. Gaps come out dark and open surfaces come out white.

**Path tracer** follows light backwards from the camera, bouncing at random until it reaches a light or leaves the scene. Russian roulette ends weak paths early without changing the average.

**The numbered path tracers** all give the same image as the basic one, with different amounts of noise. The files share one structure, so comparing two of them shows exactly what changed:

```bash
diff core/algorithms/path_tracer.py core/algorithms/path_tracer_2_nee.py
```

| File | The one idea | Compare with |
| --- | --- | --- |
| `path_tracer_1_uniform.py` | Bounce in every direction equally often. This is what importance sampling improves on | `path_tracer.py` |
| `path_tracer_2_nee.py` | Next event estimation: aim a ray at a light from every surface | `path_tracer.py` |
| `path_tracer_3_mis.py` | Multiple importance sampling: combine aiming with bouncing | `path_tracer_2_nee.py` |
| `path_tracer_4_stratified.py` | Spread the shadow rays evenly along the light | `path_tracer_2_nee.py` |
| `path_tracer_5_resampled.py` | Consider several spots on the light, then test one good one | `path_tracer_2_nee.py` |
| `path_tracer_6_control_variate.py` | Start from the exact unshadowed light, and sample only the shadows | `path_tracer_2_nee.py` |

`01_single.toml` shows the differences best. In scenes with shiny triangles, most of the remaining noise comes from light that reaches a surface by way of a mirror. Aiming cannot find that light, so there the numbered tracers improve on the basic one much less.

Some things to know before showing it to a class:

- The basic path tracer only finds the light by chance, so it is noisy for the first few seconds. `path_tracer_2_nee.py` fixes that by aiming at lights.
- Empty space is black, and there are no walls. Surfaces that face away from the light are dark unless light bounces onto them. `05_mirrors.toml` is nearly black, because most of its mirrors reflect empty space.
- A 2D world changes some constants from the textbook. A diffuse BRDF is `albedo / 2` rather than `albedo / pi`, and light from a small source falls off with distance rather than distance squared. `core/brdf.py` explains the first.
- Materials have only a color and a specularity for now. Specularity blends between a diffuse surface and a perfect mirror. There are no glossy reflections yet.

## Follow the rays

Two modes play what the chosen algorithm really does, one step at a time.

**Single ray** follows one path from the selected pixel. A ray travels to a surface, the distribution of directions appears there, one direction is picked at random, and the path goes on. Dashed yellow lines are shadow rays, which only check whether a light can be seen. At the end, any light runs back along the path to the camera. The color of a ray is the color of the light it can still carry.

**All rays** does the same for every pixel at once. The path of the selected pixel stands out, and its first path is the same one that *Single ray* starts with.

| Key | What it does |
| --- | --- |
| Right | The next step. After the last one, a new random path starts |
| Left | Back one step, also into earlier paths |
| Up, down | Select another pixel |
| Space | Plays and pauses the rays. In these modes, use the **Play** button to move the scene |

Things to try:

- `path_tracer` in *Single ray*: most paths come back black. **Find light** skips to the next one that does not. Then choose `path_tracer_2_nee` and see how often it finds light.
- `path_tracer_4_stratified`: four shadow rays, spread evenly over the light.
- `07_turning_mirror.toml` with pixel 42: step to the end of a path, then press **Play**. The path follows the mirror, and light comes back only at the right angle.

## Rasterization

The **Rasterize** mode steps through `core/rasterizer.py`, the textbook z-buffer algorithm. A path tracer asks each pixel which surface it sees. A rasterizer asks each triangle which pixels it covers, and a depth buffer keeps the nearest surface.

Start with `08_overlap.toml`. Each step has a name, shown at the top, and is meant to match one slide:

| Step | What to say | In `core/rasterizer.py` |
| --- | --- | --- |
| Clear | Every pixel starts black and infinitely far away | `rasterize` |
| Transform | Find the depth and height of each corner, as the camera sees it | `to_camera_space` |
| Project | Divide height by depth to find where the corner lands in the image | `project` |
| Cull | Drop the sides that face away | `faces_camera` |
| Cover | A pixel is covered if its center lies between the two ends of a side | `covered_pixels` |
| Depth | Find how far away the surface is at each covered pixel | `interpolate_depth` |
| Test | Draw only where it is nearer than what is there | The `if` in `draw_triangle` |
| Done | Every pixel shows the nearest surface | |

The six steps from Transform to Test repeat for each triangle. The keys are the same as in the ray modes: left and right step, up and down select a pixel, and space plays. **Next triangle** skips the rest of the current one.

While this mode is on, the image strip shows the color buffer, and the bars above it are the depth buffer. The Algorithm menu has no effect on them.

Things to try:

- **Draw** changes the order of the triangles. The final image stays the same, because of the depth buffer.
- Turn **Depth test** off and draw *Near to far*: the furthest triangle ends up on top. *Far to near* gives the right image again. That is the painter's algorithm.
- `09_crossing.toml` with **Depth test** off: the triangles cut through each other, so no order is right. With the depth test on, it works.

Things to know before showing it to a class:

- Everything has one dimension less than in a textbook. There, a solid object is made of flat triangles, and each covers an area of the image. Here, a solid object is a triangle made of flat sides, and each side covers a stretch of the row of pixels.
- The lines from the camera only show which surface point belongs to which pixel. A rasterizer never searches along them, as a ray tracer does.
- Depth is measured straight ahead, not along those lines.
- There is no lighting, so each surface shows its plain color. Sides that reach behind the camera are cut off first (`clip`), which has no step of its own.

## Visualizations

"One pixel" and "one point" always mean the selected pixel, and the first surface that its middle sees. Brightness is the average of red, green and blue.

**Panels**, for the two boxes:

| Panel | What it shows | Try this |
| --- | --- | --- |
| Variance of every pixel | How much single samples differ, and how much the average still does. The gap between the curves is the number of samples | Press **Keep curve**, then choose another algorithm |
| One pixel: average | The average after 1 sample, 2 samples and so on, with the range the exact answer is probably in | Compare a pixel at the edge of a triangle with one in the middle |
| One pixel: error | The expected and the actual error. Four times the samples halve the expected error | Keep the curve of `path_tracer`, then choose `path_tracer_2_nee` |
| One pixel: its samples | A histogram of what single samples returned | `path_tracer` returns mostly black. `path_tracer_6_control_variate` returns nearly the same value each time |
| BRDF: where rays go | Rays bouncing off one surface: where they are sent, and how much light is reflected from there | Drag the specularity. Or choose `sample_uniform`, and see that the two shapes no longer match |
| One point: light x BRDF | The rendering equation as graphs: arriving light, times the share reflected, gives the light to the viewer. Direct light only | Play `07_turning_mirror.toml` with a pixel on the mirror selected |
| Compare path tracers | All path tracers side by side, each with the same time rather than the same number of samples | The winner depends on the scene |

**Modes**, drawn over the scene:

| Mode | What it shows |
| --- | --- |
| BRDF at every pixel | The diffuse lobe and the mirror direction where each pixel's ray lands. The mirror line lights up when it ends at a light |
| All directions from one point | Every way a ray could bounce. The bright ones reach a light |

The actual error is measured against the latest average, since the exact answer is not known. The expected error is not reliable for the first few samples, or while a pixel has not found any light yet.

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

These compare the renderers with exact answers for simple scenes, compare the rasterizer with ray tracing in every scene, and check that Russian roulette does not change the average.

## Status

This is an early version. It has been run on one Apple Silicon Mac with Python 3.13. It has **not been tested on Windows**, or on an Intel Mac. The GUI library, [Dear PyGui](https://pypi.org/project/dearpygui/), offers ready-made installs for Windows and for Apple Silicon Macs on macOS 13 or newer, but none for Intel Macs, so an Intel Mac will probably not work.

[ROADMAP.md](ROADMAP.md) lists what is planned, in order.
