"""Record what the rasterizer does with each triangle, so that it can be drawn.

    for draw in record_raster(scene):
        draw.corners, draw.sides, draw.fragments ...

Like engine/record.py, this runs a private copy of the student-readable file,
core/rasterizer.py, with its functions swapped for ones that take notes. So what
is shown is what that file really does, and an edit to it shows up after Reload.
"""

from dataclasses import dataclass, field, replace
from pathlib import Path

import numpy as np

from core.rasterizer import to_camera_space
from engine.render import load_algorithm

FILE = Path(__file__).parents[1] / "core" / "rasterizer.py"


@dataclass
class Side:
    """One side of a triangle. Points are (depth, height), as the camera sees them."""

    start: np.ndarray  # after clipping
    end: np.ndarray
    places: list = field(default_factory=list)  # where the two ends land in the image
    faces_camera: bool = False
    pixels: range = range(0)  # the ones it covers


@dataclass
class Fragment:
    """The part of a side that is seen through one pixel."""

    pixel: int
    depth: float
    written: bool = False  # did it pass the depth test?


@dataclass
class Draw:
    """Everything that happened to one triangle."""

    triangle: object
    color_before: np.ndarray
    depth_before: np.ndarray
    color_after: np.ndarray = None
    depth_after: np.ndarray = None
    corners: list = field(default_factory=list)  # (depth, height) of each
    sides: list = field(default_factory=list)  # without those behind the camera
    fragments: list = field(default_factory=list)


def record_raster(scene, order="file", depth_test=True):
    """Rasterize a scene, and return one Draw for each triangle.

    `order` is "file", or "far" or "near" for what to draw first. Without the
    depth test, each triangle is drawn over all earlier ones.
    """
    if order != "file":
        def distance(triangle):
            return np.mean([to_camera_space(scene.camera, v)[0] for v in triangle.vertices])
        scene = replace(scene, objects=sorted(scene.objects, key=distance, reverse=order == "far"))

    rasterize = load_algorithm(FILE, "rasterize", "scene")  # a fresh copy, safe to change
    names = rasterize.__globals__
    draws = []

    def watch(name, note):
        """Swap a function for one that also calls note(result, arguments)."""
        original = names[name]

        def watched(*args):
            result = original(*args)
            note(result, args)
            return result

        names[name] = watched

    def clipped(side, args):
        if side is not None:
            draws[-1].sides.append(Side(*side))

    watch("to_camera_space", lambda corner, args: draws[-1].corners.append(corner))
    watch("clip", clipped)
    watch("project", lambda place, args: draws[-1].sides[-1].places.append(place))
    watch("faces_camera", lambda answer, args: setattr(draws[-1].sides[-1], "faces_camera", bool(answer)))
    watch("covered_pixels", lambda pixels, args: setattr(draws[-1].sides[-1], "pixels", pixels))
    watch("interpolate_depth",
          lambda depth, args: draws[-1].fragments.append(Fragment(args[0], float(depth))))

    draw_triangle = names["draw_triangle"]

    def watched_draw(camera, triangle, color_buffer, depth_buffer):
        draw = Draw(triangle, color_buffer.copy(), depth_buffer.copy())
        draws.append(draw)
        if not depth_test:
            depth_buffer[:] = np.inf  # forget what is there, so that everything passes
        tested = depth_buffer.copy()
        draw_triangle(camera, triangle, color_buffer, depth_buffer)
        for fragment in draw.fragments:
            fragment.written = bool(tested[fragment.pixel] != depth_buffer[fragment.pixel])
        if not depth_test:  # keep the depth of what is on top, to show it
            untouched = np.isinf(depth_buffer)
            depth_buffer[untouched] = draw.depth_before[untouched]
        draw.color_after, draw.depth_after = color_buffer.copy(), depth_buffer.copy()

    names["draw_triangle"] = watched_draw
    rasterize(scene)
    return draws
