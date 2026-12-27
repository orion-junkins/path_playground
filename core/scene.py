"""What a scene is made of: a camera, some objects, and some lights.

The world is the unit square. x runs left to right and y runs bottom to top,
both from 0 to 1. Directions are angles in degrees, counterclockwise from +x,
so 0 points right, 90 points up, and -90 points down.
"""

from dataclasses import dataclass, field
from functools import cached_property

import numpy as np

from core.rays import Ray
from engine.color import screen_to_light
from engine.intersect import Segments


def unit_vector(degrees):
    """The direction that an angle points in."""
    radians = np.radians(degrees)
    return np.array([np.cos(radians), np.sin(radians)])


@dataclass
class Material:
    """How a surface looks."""

    color: tuple = (0.8, 0.8, 0.8)  # red, green, blue as on screen, each 0 to 1
    specularity: float = 0.0  # 0 is fully diffuse, 1 is a perfect mirror

    @cached_property
    def albedo(self):
        """The fraction of red, green and blue light that is reflected."""
        return screen_to_light(self.color)


@dataclass
class Triangle:
    vertices: np.ndarray  # three (x, y) corners, counterclockwise
    material: Material = field(default_factory=Material)


@dataclass
class Camera:
    """A pinhole camera. In 2D, the image it sees is a single row of pixels."""

    position: tuple = (0.06, 0.5)
    direction: float = 0.0
    fov: float = 70.0  # full angle of view, in degrees
    pixels: int = 64

    def ray(self, pixel, offset):
        """A ray through a pixel. Pixel 0 is at the top of the view.

        `offset` says where in the pixel, from 0 (its top) to 1 (its bottom).
        """
        forward = unit_vector(self.direction)
        up = unit_vector(self.direction + 90)
        # The pixels lie on a flat line at distance 1 in front of the camera.
        half_height = np.tan(np.radians(self.fov / 2))
        height = half_height * (1 - 2 * (pixel + offset) / self.pixels)
        direction = forward + height * up
        return Ray(np.array(self.position), direction / np.linalg.norm(direction))


@dataclass
class AreaLight:
    """A glowing line segment. In 2D, an "area" light has a width, not an area."""

    position: tuple = (0.55, 0.96)  # the middle of the segment
    direction: float = -90.0  # the way the light faces
    width: float = 0.3
    color: tuple = (1.0, 0.95, 0.85)
    intensity: float = 6.0

    @cached_property
    def emission(self):
        """The light given off in each direction the light faces."""
        return screen_to_light(self.color) * self.intensity

    @property
    def endpoints(self):
        along = unit_vector(self.direction + 90) * self.width / 2
        middle = np.array(self.position)
        return middle - along, middle + along

    def cosine_coverage(self, point, normal):
        """How much of the view from a surface this light fills, ignoring shadows.

        This is the integral of cos(angle to the normal) over the directions
        that lead to the light. It runs from 0 to 2, which is the whole view.
        The integral of cos is sin, and the sine of a direction's angle is how
        far it leans along the surface, so only the light's two ends matter.
        """
        start, end = (e - point for e in self.endpoints)
        if np.dot(start + end, unit_vector(self.direction)) >= 0:
            return 0.0  # the point is behind the light

        # Cut off any part of the light that is below the surface.
        start_height, end_height = np.dot(start, normal), np.dot(end, normal)
        if start_height <= 0 and end_height <= 0:
            return 0.0
        if start_height * end_height < 0:
            level = start + (end - start) * start_height / (start_height - end_height)
            start, end = (level, end) if start_height < 0 else (start, level)

        tangent = np.array([-normal[1], normal[0]])
        sines = [np.dot(e, tangent) / np.linalg.norm(e) for e in (start, end)]
        return abs(sines[1] - sines[0])


@dataclass
class LightSample:
    """A point picked on a light, as seen from a surface."""

    direction: np.ndarray  # from the surface towards the light, length 1
    distance: float
    emission: np.ndarray  # light given off towards the surface
    pdf: float  # density of this direction, per radian

    def reached_by(self, hit):
        """Did a ray sent in this direction get here, or hit something first?"""
        return hit is None or hit.distance > self.distance - 1e-6


@dataclass
class Scene:
    name: str
    description: str = ""
    camera: Camera = field(default_factory=Camera)
    objects: list = field(default_factory=list)
    lights: list = field(default_factory=lambda: [AreaLight()])

    def intersect(self, ray, include_lights=True):
        """The first Hit along the ray, or None if it leaves the scene."""
        return self._segments.nearest_hit(ray, include_lights)

    def sample_light(self, point, position):
        """Aim from a point at a spot on the lights. Returns a LightSample.

        Imagine all of the lights laid end to end. `position` says where along
        that line, from 0 to 1, so a random number picks every spot equally often.
        """
        if not self.lights:
            return LightSample(np.array([0.0, 1.0]), 0.0, np.zeros(3), np.inf)

        along = position * sum(light.width for light in self.lights)
        for light in self.lights:
            if along < light.width:
                break
            along -= light.width

        start, end = light.endpoints
        to_light = start + (end - start) * along / light.width - point
        distance = np.linalg.norm(to_light)
        direction = to_light / distance
        facing = unit_vector(light.direction)
        if np.dot(direction, facing) >= 0:  # seen from behind, where it is dark
            return LightSample(direction, distance, np.zeros(3), np.inf)
        return LightSample(
            direction, distance, light.emission, self.light_pdf(direction, distance, facing)
        )

    def light_pdf(self, direction, distance, light_normal):
        """How likely sample_light is to pick the direction to a spot on a light.

        Every spot is equally likely, with density 1 / (total width). As seen
        from a surface, though, a stretch of light looks smaller when it is far
        away or tilted. The same probability then fits into fewer radians, so
        the density per radian goes up.
        """
        total_width = sum(light.width for light in self.lights)
        tilt = abs(np.dot(direction, light_normal))
        return distance / (tilt * total_width)

    @cached_property
    def _segments(self):
        return Segments(self.objects, self.lights)
