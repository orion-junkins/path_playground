"""Stratified sampling: spread the samples out so that they do not clump.

Builds on:     path_tracer_2_nee.py
What changes:  one shadow ray per strip of the light, instead of one anywhere.

Independent random spots often land close together and tell us the same thing
twice. Here the light is cut into equal strips, and each strip gets one random
spot. A soft shadow then always sees some of both the lit and the hidden part.

Each sample costs more rays, so compare it with NEE after an equal time rather
than after an equal number of samples.
"""

import numpy as np

from core.brdf import reflected_fraction, sample_brdf
from core.rays import Ray

BLACK = np.zeros(3)
WHITE = np.ones(3)

STRIPS = 4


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

        # Aim at a random spot in each strip of the lights, and average.
        for strip in range(STRIPS):
            spot = scene.sample_light(hit.point, (strip + rng.random()) / STRIPS)
            shadow = scene.intersect(Ray(hit.point, spot.direction))
            if spot.reached_by(shadow):
                reflected = reflected_fraction(hit.material, spot.direction, hit.normal)
                light = light + throughput * reflected * spot.emission / spot.pdf / STRIPS

        # Bounce.
        direction, weight, pdf = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
