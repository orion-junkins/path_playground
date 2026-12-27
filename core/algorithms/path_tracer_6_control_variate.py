"""Control variates: start from an exact answer, and sample only the correction.

Builds on:     path_tracer_2_nee.py
What changes:  the light is added in full, then shadows are taken away.

Without shadows, the light that a surface receives from a light source has an
exact formula, so there is no need to estimate it. Only the shadows are unknown.
So add the exact amount, aim at a random spot, and if something blocks it, take
away what that spot would have sent.

Where nothing blocks the light, direct light has no noise at all. Where most of
it is blocked this can be noisier than NEE, and a single sample can even be
negative. The average is still correct.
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

        # Add all of the light that would arrive if nothing cast a shadow. The
        # diffuse BRDF is the same in every direction, so it stays outside the sum.
        brdf = (1 - hit.material.specularity) * hit.material.albedo / 2
        for source in scene.lights:
            coverage = source.cosine_coverage(hit.point, hit.normal)
            light = light + throughput * brdf * source.emission * coverage

        # Aim at a random spot on a light. If it is blocked, take its light away.
        spot = scene.sample_light(hit.point, rng.random())
        shadow = scene.intersect(Ray(hit.point, spot.direction))
        if not spot.reached_by(shadow):
            reflected = reflected_fraction(hit.material, spot.direction, hit.normal)
            light = light - throughput * reflected * spot.emission / spot.pdf

        # Bounce.
        direction, weight, pdf = sample_brdf(hit.material, ray.direction, hit.normal, rng)
        throughput = throughput * weight

        # Russian roulette: the less light a path carries, the likelier it ends.
        survival = min(throughput.max(), 0.95)
        if rng.random() >= survival:
            return light
        throughput = throughput / survival

        ray = Ray(hit.point, direction)
