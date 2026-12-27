"""What a scene is made of: a camera, some objects, and some lights.

The world is the unit square. x runs left to right and y runs bottom to top,
both from 0 to 1. Directions are angles in degrees, counterclockwise from +x,
so 0 points right, 90 points up, and -90 points down.
"""

from dataclasses import dataclass, field

import numpy as np


def unit_vector(degrees):
    """The direction that an angle points in."""
    radians = np.radians(degrees)
    return np.array([np.cos(radians), np.sin(radians)])


@dataclass
class Material:
    """How a surface looks."""

    color: tuple = (0.8, 0.8, 0.8)  # red, green, blue, each 0 to 1
    specularity: float = 0.0  # 0 is fully diffuse, 1 is a perfect mirror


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


@dataclass
class AreaLight:
    """A glowing line segment. In 2D, an "area" light has a width, not an area."""

    position: tuple = (0.55, 0.96)  # the middle of the segment
    direction: float = -90.0  # the way the light faces
    width: float = 0.3
    color: tuple = (1.0, 0.95, 0.85)
    intensity: float = 1.0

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
