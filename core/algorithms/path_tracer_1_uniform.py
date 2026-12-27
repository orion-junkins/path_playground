"""Uniform sampling: a path tracer that bounces in any direction, equally often.

Compare with: path_tracer.py
What changes:  sample_uniform (in core/brdf.py) picks the bounce.

A diffuse surface reflects little of the light that arrives at a shallow angle.
This version ignores that and spends as many rays there as anywhere else. The
average is the same, but the samples differ more from each other, so the image is
noisier.

path_tracer.py picks directions near the normal more often, in proportion to the
cosine. Putting samples where they matter most is called importance sampling.
"""

import numpy as np

from core.brdf import sample_uniform
from core.rays import Ray

BLACK = np.zeros(3)
WHITE = np.ones(3)


def radiance(scene, ray, rng):
    """One random sample of the light that arrives along a camera ray."""
    light = BLACK
    throughput = WHITE

    while True:
        hit = scene.intersect(ray)
        if hit is None:
            return light  # the path left the scene
        if hit.material is None:
            return light + throughput * hit.emission  # the path found a light

        # Bounce.
        direction, weight, _ = sample_uniform(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
