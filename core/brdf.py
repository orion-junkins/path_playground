"""How light bounces off a surface.

To follow a path, a renderer needs a random direction for the next bounce and
a weight that says how much of the light from there is reflected:

    weight = BRDF * cos(angle to the normal) / (probability of that direction)

In 3D the directions above a surface form a hemisphere. In 2D they form a half
circle, so some familiar constants change. The cosine adds up to 2 over the
half circle, where in 3D it adds up to pi over the hemisphere.
"""

import numpy as np


def sample_cosine(normal, rng):
    """A random direction above the surface, more often near the normal.

    The probability density is cos(angle) / 2. Picking a point evenly along the
    flat base of the half circle, then moving straight up to the arc, gives
    exactly that.
    """
    along = 2 * rng.random() - 1
    up = np.sqrt(1 - along * along)
    tangent = np.array([-normal[1], normal[0]])
    return along * tangent + up * normal


def reflect(direction, normal):
    """The mirror direction."""
    return direction - 2 * np.dot(direction, normal) * normal


def sample_brdf(material, incoming, normal, rng):
    """Pick the next direction. Returns (direction, weight).

    The material is a blend of a mirror and a diffuse surface. Rather than
    follow both, pick one at random, with `specularity` as the chance of the
    mirror. That chance cancels out of the weight.
    """
    if rng.random() < material.specularity:
        # A mirror sends light one way only, tinted by the surface color.
        return reflect(incoming, normal), material.albedo

    # The diffuse BRDF is albedo / 2, the same in every direction. The weight is
    # (albedo / 2) * cos / (cos / 2), which leaves just the albedo.
    return sample_cosine(normal, rng), material.albedo
