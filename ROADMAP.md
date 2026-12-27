# Roadmap

What is planned for 2DPT, in priority order, and why.

## Goals

1. **Short term: a 30 minute talk that sells the course.** It will be previewed in classrooms this term. It needs things that move, look good on a projector, and make one idea click at a time.
2. **Longer term: exercises.** Parts of the code will be removed so that students write them again. So the code in `core/` has to stay short, regular and easy to cut pieces out of, with tests that can check a student's version.

## Features

Groundwork comes first, because the visualizations are built on it. After that, features are ordered by how much they add to the talk.

| # | Feature | Why it is here | Status |
| --- | --- | --- | --- |
| 1 | Pixel count set by the scene file | Already in place: `pixels` under `[camera]` | Done |
| 2 | Groundwork: pluggable panels and modes, recorded paths | Every visualization below needs it | Done |
| 3 | Subpixel sampling toggle: pixel center, or anywhere in the pixel | Small, and shows where soft edges come from | Done |
| 4 | Animated objects with play and pause, and two example scenes: a triangle moving up and down, and a rotating mirror | The quickest way to show how the scene and the 1D image relate | Done |
| 5 | Better path tracers: next event estimation, then other classical variance reduction | The core of the course. Every file keeps the same structure, so the key difference stands out | Done |
| 6 | Single ray mode: step through one path with the arrow keys, for a pixel you choose, showing the BRDF distribution at each hit | The centerpiece of the talk | Done |
| 7 | BRDF visualizations | Open ended. Shares the drawing of distributions with 6 | Done |
| 8 | Variance of every pixel as the image converges | Makes 5 visible: the same scene, less noise | Done |
| 9 | Variance of one pixel over time | The same, in detail. Shows that four times the samples halve the noise | Done |
| 10 | All rays mode: the steps of 6 for every pixel at once | Chaotic, so it comes after students understand one ray | Done |
| 11 | More views: the rendering equation at one point, all directions from one point, and the path tracers racing on equal time | Each makes one idea visible that is hard to say in words | Done |
| 12 | Rasterize mode: step through a textbook rasterizer with a depth buffer, one named step per slide | The other classic way to make an image, and a contrast to tracing rays | On a feature branch |

## Ideas for later

- Exercises: remove a function body from `core/`, and let `tests/` check the student's version.
- Glossy materials, between diffuse and mirror.
- More scenes, including closed rooms where light bounces many times.
- Faster rendering. The renderer is plain Python on one processor core, which is enough for 64 pixels but shows in animated scenes.
- Testing on Windows.
