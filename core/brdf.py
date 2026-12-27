"""How light bounces off a surface.

To follow a path, a renderer needs a random direction for the next bounce and
a weight that says how much of the light from there is reflected:

    weight = BRDF * cos(angle to the normal) / (probability of that direction)

In 3D the directions above a surface form a hemisphere. In 2D they form a half
circle, so some familiar constants change. The cosine adds up to 2 over the
half circle, where in 3D it adds up to pi over the hemisphere.

All probabilities here are densities (pdfs) per radian of direction.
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
    """Pick the next direction. Returns (direction, weight, pdf).

    The material is a blend of a mirror and a diffuse surface. Rather than
    follow both, pick one at random, with `specularity` as the chance of the
    mirror. That chance cancels out of the weight.

    The pdf says how likely the direction was. A mirror puts all of its
    probability into a single direction, so its density there is infinite.
    """
    if rng.random() < material.specularity:
        # A mirror sends light one way only, tinted by the surface color.
        return reflect(incoming, normal), material.albedo, np.inf

    # The diffuse BRDF is albedo / 2, the same in every direction. The weight is
    # (albedo / 2) * cos / (cos / 2), which leaves just the albedo.
    direction = sample_cosine(normal, rng)
    return direction, material.albedo, diffuse_pdf(material, direction, normal)


def sample_uniform(material, incoming, normal, rng):
    """Like sample_brdf, but diffuse bounces ignore the cosine."""
    if rng.random() < material.specularity:
        return reflect(incoming, normal), material.albedo, np.inf

    angle = np.pi * (rng.random() - 0.5)  # from the normal, up to 90 degrees each way
    tangent = np.array([-normal[1], normal[0]])
    direction = np.cos(angle) * normal + np.sin(angle) * tangent

    # The weight is BRDF * cos / pdf. Here the cosine does not cancel out.
    pdf = 1 / np.pi
    weight = material.albedo / 2 * np.cos(angle) / pdf
    return direction, weight, (1 - material.specularity) * pdf


def diffuse_pdf(material, direction, normal):
    """How likely sample_brdf is to pick this direction by a diffuse bounce."""
    cos = max(0.0, np.dot(direction, normal))
    return (1 - material.specularity) * cos / 2


def reflected_fraction(material, direction, normal):
    """BRDF * cos: how much light from this direction is reflected to the viewer.

    Use this when something other than the BRDF chose the direction, such as
    aiming at a light. Only the diffuse part counts. A mirror reflects a single
    direction, and the chance of aiming at exactly that one is zero.
    """
    cos = max(0.0, np.dot(direction, normal))
    return (1 - material.specularity) * material.albedo / 2 * cos
