"""Describe directions at a surface, for the views that draw BRDFs.

Directions here are angles from the normal, in degrees. In the drawings the
normal points up, -90 lies along the surface to the left and 90 to the right.
"""

import inspect

import numpy as np

import core.brdf
from core.rays import Ray

UP = np.array([0.0, 1.0])
RIGHT = np.array([1.0, 0.0])


def to_angle(direction, normal):
    """The angle of a direction that points away from the surface."""
    right = np.array([normal[1], -normal[0]])
    return float(np.degrees(np.arctan2(np.dot(direction, right), np.dot(direction, normal))))


def from_angle(angle, normal):
    right = np.array([normal[1], -normal[0]])
    return np.cos(np.radians(angle)) * normal + np.sin(np.radians(angle)) * right


def first_hit(scene, pixel):
    """What the middle of a pixel sees, as (ray, hit). The hit is None unless it is an object."""
    ray = scene.camera.ray(pixel, 0.5)
    hit = scene.intersect(ray)
    return ray, hit if hit is not None and hit.material is not None else None


def brdf_samplers():
    """The functions in core/brdf.py that pick a bounce, as {name: function}."""
    wanted = ["material", "incoming", "normal", "rng"]
    return {
        name: function
        for name, function in inspect.getmembers(core.brdf, inspect.isfunction)
        if list(inspect.signature(function).parameters) == wanted
    }


class BounceCounter:
    """Bounce many rays off a flat surface, and count where they go.

    It only looks at what the sampler returns, so it stays true for any BRDF.
    """

    BINS = 36

    def __init__(self, sampler, material, arriving_from):
        self.sampler, self.material = sampler, material
        self.incoming = -from_angle(arriving_from, UP)
        self.mirror = core.brdf.reflect(self.incoming, UP)
        self.total = 0
        self.mirror_rays, self.mirror_light = 0, 0.0
        self.rays = np.zeros(self.BINS)
        self.light = np.zeros(self.BINS)
        self.latest = []  # the angles picked by the last call to `add`
        self._rng = np.random.default_rng(0)

    def add(self, count):
        self.latest = []
        for _ in range(count):
            direction, weight = self.sampler(self.material, self.incoming, UP, self._rng)[:2]
            angle, light = to_angle(direction, UP), float(np.mean(weight))
            self.latest.append(angle)
            if np.allclose(direction, self.mirror):  # only a mirror picks exactly this
                self.mirror_rays += 1
                self.mirror_light += light
            else:
                index = min(int((angle + 90) / 180 * self.BINS), self.BINS - 1)
                self.rays[index] += 1
                self.light[index] += light
        self.total += count

    def densities(self):
        """Per radian: how many rays go each way, and how much light they stand for."""
        scale = max(self.total, 1) * np.pi / self.BINS
        return self.rays / scale, self.light / scale

    @property
    def reflected(self):
        """The fraction of light that is reflected in all directions together."""
        return (self.light.sum() + self.mirror_light) / max(self.total, 1)


def look_around(scene, hit, angles):
    """What a surface point sees in each direction: a list of hits, or None."""
    return [scene.intersect(Ray(hit.point, from_angle(angle, hit.normal))) for angle in angles]
