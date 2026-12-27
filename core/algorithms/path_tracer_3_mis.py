"""Multiple importance sampling (MIS): combine aiming at lights with bouncing.

Builds on:     path_tracer_2_nee.py
What changes:  light found by bouncing counts too, and both are weighted.

Aiming works well for small or distant lights. It works badly right next to a
light, where a few spots matter far more than the rest. Bouncing is the opposite:
it easily finds a light that fills the view.

So use both. When either one finds light, ask how likely each was to pick that
direction, and trust the likelier one more. The two weights add up to 1, so
nothing is counted twice.

This is the safe choice, not always the best one. Where aiming alone is already
nearly perfect, sharing with the noisier bounces makes the image a bit noisier.
"""

import numpy as np

from core.brdf import diffuse_pdf, reflected_fraction, sample_brdf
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
            # The bounce found a light. Aiming could have found it too, so share.
            aim_pdf = scene.light_pdf(ray.direction, hit.distance, hit.normal)
            return light + throughput * hit.emission * share(pdf, aim_pdf)

        # Aim at a random spot on a light. Bouncing could have found it too, so share.
        spot = scene.sample_light(hit.point, rng.random())
        shadow = scene.intersect(Ray(hit.point, spot.direction))
        if spot.reached_by(shadow):
            reflected = reflected_fraction(hit.material, spot.direction, hit.normal)
            bounce_pdf = diffuse_pdf(hit.material, spot.direction, hit.normal)
            light = light + (
                throughput * reflected * spot.emission / spot.pdf * share(spot.pdf, bounce_pdf)
            )

        # Bounce.
        direction, weight, pdf = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)


def share(this_pdf, other_pdf):
    """The balance heuristic: this / (this + other).

    Written this way it also works when this_pdf is infinite, as it is after a
    mirror. Aiming can never find that direction, so the bounce gets a full share.
    """
    return 1 / (1 + other_pdf / this_pdf)
