"""Path tracing: follow light backwards, from the camera to a light source.

At each surface the path bounces in a random direction, chosen by the material.
The throughput tracks how much light survives all of the bounces so far. If the
path reaches a light, the camera sees that light times the throughput.

A path could bounce forever. Russian roulette ends it at random, and makes the
paths that survive count for more, so the average stays correct.
"""

import numpy as np

from core.brdf import sample_brdf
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
        direction, weight, _ = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
