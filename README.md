# 2DPT

A toy 2D path tracer for teaching the basics of path tracing and appearance modeling for physically based rendering. Because the world is two-dimensional, the rendered "image" is just a 1D histogram.

It is meant to support an undergraduate computer graphics course. It starts small, and features are added incrementally.

## Design principle

The core conceptual code (the path tracing loop, BRDF definitions, and so on) stays isolated from the boilerplate (visualization, GUI, optimizations), so that students can read the ideas without wading through the plumbing.
