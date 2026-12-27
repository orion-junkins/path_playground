"""Ambient occlusion: how open is the space around each visible point?

Look from the camera to the first surface. From there, send one ray in a random
direction. If something is close by in that direction, the point is blocked and
counts as black. Otherwise it counts as white. Averaged over many samples,
corners and gaps come out dark and open surfaces come out bright.

This ignores the lights and the materials, so it is not real light transport.
"""

import numpy as np

from core.brdf import sample_cosine
from core.rays import Ray

BLACK = np.zeros(3)
WHITE = np.ones(3)

REACH = 0.3  # only things closer than this block a point


def radiance(scene, ray, rng):
    """One random sample of the brightness seen along a camera ray."""
    hit = scene.intersect(ray, include_lights=False)
    if hit is None:
        return BLACK

    # Directions near the normal matter more, so they are picked more often.
    direction = sample_cosine(hit.normal, rng)
    blocker = scene.intersect(Ray(hit.point, direction), include_lights=False)

    if blocker is not None and blocker.distance < REACH:
        return BLACK
    return WHITE
