"""Next event estimation (NEE): aim at the lights instead of waiting to hit one.

Builds on:     path_tracer.py
What changes:  every surface also sends a ray straight at a light.

The basic path tracer finds a small light only by luck, so most of its paths
return black. Here every surface picks a random spot on a light and checks that
nothing is in the way. That check is called a shadow ray.

Each light must be counted once. Light that aiming covers is therefore skipped
when a path happens to run into it.
"""

import numpy as np

from core.brdf import reflected_fraction, sample_brdf
from core.rays import Ray

BLACK = np.zeros(3)
WHITE = np.ones(3)


def radiance(scene, ray, rng):
    """One random sample of the light that arrives along a camera ray."""
    light = BLACK
    throughput = WHITE
    pdf = np.inf  # how likely the last direction was; infinite if there was no choice

    while True:
        hit = scene.intersect(ray)
        if hit is None:
            return light  # the path left the scene
        if hit.material is None:
            # Light was already aimed for at every diffuse bounce. Count it here
            # only if aiming could not have found it: after a mirror, or when the
            # camera looks straight at it.
            if pdf == np.inf:
                light = light + throughput * hit.emission
            return light

        # Aim at a random spot on a light.
        spot = scene.sample_light(hit.point, rng.random())
        shadow = scene.intersect(Ray(hit.point, spot.direction))
        if spot.reached_by(shadow):
            reflected = reflected_fraction(hit.material, spot.direction, hit.normal)
            light = light + throughput * reflected * spot.emission / spot.pdf

        # Bounce.
        direction, weight, pdf = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
