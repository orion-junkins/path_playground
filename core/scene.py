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

    @cached_property
    def _segments(self):
        return Segments(self.objects, self.lights)
