"""Resampled importance sampling (RIS): consider many spots, then test the best.

Builds on:     path_tracer_2_nee.py
What changes:  the shadow ray goes to a spot picked from several candidates.

The slow part of aiming at a light is tracing the shadow ray. Working out how
much light a spot would send if nothing blocked it is cheap. So look at several
spots, pick one at random in proportion to that amount, and trace a single
shadow ray to it.

This helps most when some spots matter far more than others, for example with
several lights of different brightness. It is also the idea behind ReSTIR, which
modern games use to handle thousands of lights.

Judge it by noise per ray here, not by the clock. Our scenes are so small that a
shadow ray costs little more than looking at a spot.
"""

import numpy as np

from core.brdf import reflected_fraction, sample_brdf
from core.rays import Ray

BLACK = np.zeros(3)
WHITE = np.ones(3)

CANDIDATES = 8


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

        # Work out what several random spots would add if nothing blocked them.
        spots = [scene.sample_light(hit.point, rng.random()) for _ in range(CANDIDATES)]
        amounts = np.array([
            reflected_fraction(hit.material, spot.direction, hit.normal) * spot.emission / spot.pdf
            for spot in spots
        ])
        strengths = amounts.max(axis=1)

        # Pick one, more often if it is strong, and aim at it. Strong spots are
        # picked more often, so each counts for less: divide by its strength.
        if strengths.sum() > 0:
            pick = rng.choice(CANDIDATES, p=strengths / strengths.sum())
            shadow = scene.intersect(Ray(hit.point, spots[pick].direction))
            if spots[pick].reached_by(shadow):
                light = light + throughput * amounts[pick] * strengths.mean() / strengths[pick]

        # Bounce.
        direction, weight, pdf = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
