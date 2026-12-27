"""Record what an algorithm does along one path, so that it can be drawn.

    path = record_path(algorithm_path, scene, pixel=20, seed=3)
    for step in path.steps: ...

The algorithm files know nothing about this. It runs a private copy of the
algorithm with two things swapped for ones that take notes: the scene, and the
functions the algorithm imported from core/brdf.py. The same seed always gives
the same path.

A path is a list of steps, in the order they happened:

    Traced   a ray was followed to whatever it hit
    Sampled  a new direction was picked at a surface

`throughput` is read from the algorithm's own variable of that name. If it has
none, the weights of the directions picked so far are multiplied together.
"""

import inspect
import sys
from dataclasses import dataclass, field, replace

import numpy as np

from core.rays import Hit, Ray
from engine.render import load_algorithm


@dataclass
class Traced:
    kind: str  # "camera", "bounce" along a sampled direction, or "shadow" for any other
    ray: Ray
    hit: Hit | None  # None if the ray left the scene
    throughput: np.ndarray  # light still carried when the ray set out


@dataclass
class Sampled:
    function: str  # the name of the function in core/brdf.py
    point: np.ndarray
    normal: np.ndarray
    material: object  # None if the function was not given one
    incoming: np.ndarray  # the direction the path arrived in
    direction: np.ndarray  # the direction that was picked
    weight: np.ndarray | None  # None if the function returns only a direction


@dataclass
class Path:
    pixel: int
    steps: list = field(default_factory=list)
    radiance: np.ndarray = None  # what the algorithm returned
    ending: str = ""  # "light", "escaped", or "stopped" by the algorithm
    counted: bool = False  # True if it ended at a light, and the algorithm added that light


def record_path(algorithm_path, scene, pixel, seed=0, subpixel=True):
    """Follow one path through a pixel. Raises whatever the algorithm raises."""
    path = _follow(algorithm_path, scene, pixel, seed, subpixel)
    if path.ending == "light":
        # Some algorithms skip light that they already aimed for. To find out,
        # follow the same path again with that light switched off.
        dark = _follow(algorithm_path, scene, pixel, seed, subpixel, dark_step=len(path.steps) - 1)
        path.counted = not np.array_equal(path.radiance, dark.radiance)
    return path


def _follow(algorithm_path, scene, pixel, seed, subpixel, dark_step=None):
    rng = np.random.default_rng(seed)
    path = Path(pixel)
    radiance = load_algorithm(algorithm_path)  # a fresh copy, safe to change
    notes = _Notes(path, scene, dark_step)
    for name, value in list(radiance.__globals__.items()):
        if inspect.isfunction(value) and value.__module__ == "core.brdf":
            radiance.__globals__[name] = notes.watch(value)

    ray = scene.camera.ray(pixel, rng.random() if subpixel else 0.5)
    path.radiance = np.array(radiance(notes, ray, rng), dtype=float)

    main = [s for s in path.steps if isinstance(s, Traced) and s.kind != "shadow"]
    if main and main[-1].hit is None:
        path.ending = "escaped"
    elif main and main[-1].hit.material is None:
        path.ending = "light"
    else:
        path.ending = "stopped"
    return path


class _Notes:
    """Stands in for the scene. Anything but `intersect` goes to the real one."""

    def __init__(self, path, scene, dark_step=None):
        self._path, self._scene = path, scene
        self._dark_step = dark_step  # the step whose hit gives off no light
        self._arrival = None  # the last camera or bounce ray that hit something
        self._weights = np.ones(3)

    def __getattr__(self, name):
        return getattr(self._scene, name)

    def intersect(self, ray, *args, **kwargs):
        throughput = sys._getframe(1).f_locals.get("throughput", self._weights)
        hit = self._scene.intersect(ray, *args, **kwargs)
        if len(self._path.steps) == self._dark_step and hit is not None:
            hit = replace(hit, emission=np.zeros(3))
        kind = self._kind(ray)
        self._path.steps.append(
            Traced(kind, ray, hit, np.array(np.broadcast_to(throughput, 3), dtype=float))
        )
        if kind != "shadow" and hit is not None:
            self._arrival = ray, hit
        return hit

    def _kind(self, ray):
        if not self._path.steps:
            return "camera"
        sampled = (s.direction for s in self._path.steps if isinstance(s, Sampled))
        return "bounce" if any(np.allclose(ray.direction, d) for d in sampled) else "shadow"

    def watch(self, function):
        """Wrap a function so that each direction it picks is noted."""
        signature = inspect.signature(function)

        def watched(*args, **kwargs):
            result = function(*args, **kwargs)
            direction, weight = result[:2] if isinstance(result, tuple) else (result, None)
            is_sampler = "rng" in signature.parameters and np.shape(direction) == (2,)
            if is_sampler and self._arrival:
                given = signature.bind(*args, **kwargs).arguments
                ray, hit = self._arrival
                self._path.steps.append(Sampled(
                    function.__name__, hit.point, given.get("normal", hit.normal),
                    given.get("material"), ray.direction, direction, weight,
                ))
                if weight is not None:
                    self._weights = self._weights * weight
            return result

        return watched
