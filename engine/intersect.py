"""Find what a ray hits.

In 2D every surface is made of line segments: a triangle has three of them, and
an area light is one. Tracing a ray means finding the nearest segment. All of the
segments are tested at once with NumPy, which is much faster than a Python loop.
"""

import numpy as np

from core.rays import Hit

BLACK = np.zeros(3)

# A ray that leaves a surface should not hit that same surface again because of
# rounding, so hits closer than this are ignored.
TOO_CLOSE = 1e-6


class Segments:
    """Every segment in a scene: three per triangle, then one per light.

    Each runs so that its front is on the right, going from start to end.
    """

    def __init__(self, objects, lights):
        starts, ends = [], []
        for triangle in objects:
            for i in range(3):
                starts.append(triangle.vertices[i])
                ends.append(triangle.vertices[(i + 1) % 3])
        for light in lights:
            start, end = light.endpoints
            starts.append(start)
            ends.append(end)

        self.starts = np.reshape(starts, (-1, 2))
        self.edges = np.reshape(ends, (-1, 2)) - self.starts
        right = np.stack([self.edges[:, 1], -self.edges[:, 0]], axis=1)
        self.normals = right / np.linalg.norm(right, axis=1, keepdims=True)
        self.materials = [o.material for o in objects for _ in range(3)]
        self.lights = lights

    def nearest_hit(self, ray, include_lights=True):
        """The first thing the ray hits, or None if it leaves the scene."""
        count = len(self.starts) if include_lights else len(self.materials)
        if count == 0:
            return None
        found = _nearest(ray, self.starts[:count], self.edges[:count])
        if found is None:
            return None

        index, distance = found
        point = ray.origin + distance * ray.direction
        normal = self.normals[index]
        from_front = np.dot(ray.direction, normal) < 0
        if not from_front:
            normal = -normal

        if index < len(self.materials):
            return Hit(distance, point, normal, self.materials[index], BLACK)
        # Lights only shine from the side they face.
        light = self.lights[index - len(self.materials)]
        return Hit(distance, point, normal, None, light.emission if from_front else BLACK)


def _nearest(ray, starts, edges):
    """The nearest segment along the ray, as (index, distance), or None.

    A point on the ray is     origin + t * direction,  with t > 0.
    A point on the segment is start + s * edge,        with s from 0 to 1.
    Setting them equal gives two equations for t and s, one for x and one for y.
    """
    to_start = starts - ray.origin
    facing = _cross(ray.direction, edges)
    facing = np.where(facing == 0, np.nan, facing)  # a parallel ray never hits
    t = _cross(to_start, edges) / facing
    s = _cross(to_start, ray.direction) / facing

    t = np.where((t > TOO_CLOSE) & (s >= 0) & (s <= 1), t, np.inf)
    nearest = int(t.argmin())
    if t[nearest] == np.inf:
        return None
    return nearest, float(t[nearest])


def _cross(a, b):
    """The 2D cross product, which is 0 when a and b are parallel."""
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
