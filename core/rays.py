"""Rays, and what we learn when one hits something."""

from dataclasses import dataclass

import numpy as np


@dataclass
class Ray:
    origin: np.ndarray
    direction: np.ndarray  # length 1


@dataclass
class Hit:
    """The point where a ray meets a surface."""

    distance: float
    point: np.ndarray
    normal: np.ndarray  # length 1, on the side the ray came from
    material: object  # None if the ray hit a light
    emission: np.ndarray  # light given off towards the ray; black for objects
