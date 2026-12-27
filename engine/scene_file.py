"""Read a .toml scene file into a Scene, with readable errors.

The file format is documented in the README. Anything a file leaves out takes
the default written in core/scene.py.

An object can also have an `end`: the settings it changes to over time. A scene
that moves becomes a list of Scenes, one for each frame.
"""

import math
import tomllib
from dataclasses import fields
from pathlib import Path

import numpy as np

from core.scene import AreaLight, Camera, Material, Scene, Triangle, unit_vector


class SceneError(Exception):
    """A scene file could not be understood. The message is meant for the user."""


FRAMES_PER_SECOND = 15
DURATION = 4.0  # seconds, for a moving scene that does not say

# What an object starts from when its `end` changes a setting it did not give.
_OBJECT_START = {
    "position": [0.5, 0.5],
    "size": 0.1,
    "rotation": 0.0,
    "color": list(Material().color),
    "specularity": Material().specularity,
}


def load_scene(path):
    """The scene in a file. If it moves, this is how it starts."""
    return load_frames(path)[0][0]


def load_frames(path):
    """Returns (scenes, duration): one Scene per frame, and the seconds they take.

    A scene that does not move has a single frame.
    """
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except OSError as error:
        raise SceneError(f"Cannot open {path}: {error.strerror}") from error
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise SceneError(f"{path.name} is not valid TOML: {error}") from error

    try:
        _check_keys(
            data, {"name", "description", "duration", "camera", "objects", "lights"}, "scene"
        )
        duration = _number(data.get("duration", DURATION), "duration")
        if not 0 < duration <= 60:
            raise SceneError("duration must be above 0 and at most 60 seconds")
        moves = any("end" in table for table, _ in _tables(data, "objects"))
        count = max(2, round(duration * FRAMES_PER_SECOND) + 1) if moves else 1
        times = [i / (count - 1) for i in range(count)] if moves else [0.0]
        return [_read_scene(data, path.stem, time) for time in times], duration
    except SceneError as error:
        raise SceneError(f"{path.name}: {error}") from error


# ---- one reader per kind of thing -------------------------------------------


def _read_scene(data, file_name, time):
    """The scene at a time from 0, the start, to 1, the end."""
    scene = Scene(
        name=str(data.get("name", file_name)),
        description=str(data.get("description", "")),
        camera=_read_camera(_table(data.get("camera", {}), "camera")),
        objects=[_read_triangle(_moved(t, time, w), w) for t, w in _tables(data, "objects")],
    )
    if "lights" in data:
        scene.lights = [_read_light(t, w) for t, w in _tables(data, "lights")]
    return scene


def _moved(table, time, where):
    """An object's settings at a time, part of the way from its start to its end."""
    if "end" not in table:
        return table
    end = _table(table["end"], f"{where}: end")
    start = {key: value for key, value in table.items() if key != "end"}
    for key in end:
        if key not in start and key not in _OBJECT_START:
            raise SceneError(f"{where}: end changes '{key}', which the object does not have")
    # Reading both ends first gives a clear error if either one is wrong.
    _read_triangle(start, where)
    _read_triangle({**start, **end}, f"{where}: end")

    def between(a, b):
        if isinstance(a, list):
            return [between(x, y) for x, y in zip(a, b)]
        return (1 - time) * a + time * b

    changed = {k: between(start.get(k, _OBJECT_START.get(k)), v) for k, v in end.items()}
    return {**start, **changed}


def _read_camera(table):
    camera = _fill(Camera, table, "camera")
    if not 0 < camera.fov < 180:
        raise SceneError("camera: fov must be between 0 and 180 degrees")
    if not isinstance(camera.pixels, int) or not 1 <= camera.pixels <= 4096:
        raise SceneError("camera: pixels must be a whole number from 1 to 4096")
    return camera


def _read_light(table, where):
    light = _fill(AreaLight, table, where)
    if light.width <= 0:
        raise SceneError(f"{where}: width must be above 0")
    if light.intensity < 0:
        raise SceneError(f"{where}: intensity cannot be negative")
    return light


def _read_triangle(table, where):
    placement = {"position", "size", "rotation"}
    material_keys = {f.name for f in fields(Material)}
    _check_keys(table, placement | {"vertices"} | material_keys, where)
    material = _fill(
        Material, {k: v for k, v in table.items() if k in material_keys}, where
    )

    if "vertices" in table:
        if placement & table.keys():
            raise SceneError(
                f"{where}: use either vertices or position/size/rotation, not both"
            )
        corners = table["vertices"]
        if not isinstance(corners, list) or len(corners) != 3:
            raise SceneError(f"{where}: vertices must be a list of three points")
        vertices = np.array([_numbers(c, 2, f"{where}: each vertex") for c in corners])
    else:
        # An equilateral triangle. At rotation 0 it points up.
        middle = np.array(
            _numbers(table.get("position", [0.5, 0.5]), 2, f"{where}: position")
        )
        size = _number(table.get("size", 0.1), f"{where}: size")
        rotation = _number(table.get("rotation", 0.0), f"{where}: rotation")
        if size <= 0:
            raise SceneError(f"{where}: size must be above 0")
        vertices = np.array(
            [middle + size * unit_vector(rotation + a) for a in (90, 210, 330)]
        )

    (ax, ay), (bx, by), (cx, cy) = vertices
    doubled_area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if abs(doubled_area) < 1e-9:
        raise SceneError(f"{where}: the three corners lie on one line")
    if doubled_area < 0:  # keep every triangle counterclockwise
        vertices = vertices[::-1]
    return Triangle(vertices, material)


# ---- shared checks -----------------------------------------------------------


def _fill(kind, table, where):
    """Build a dataclass from a table, leaving missing keys at their defaults."""
    _check_keys(table, {f.name for f in fields(kind)}, where)
    values = {}
    for key, value in table.items():
        label = f"{where}: {key}"
        if key == "color":
            values[key] = _numbers(value, 3, label)
            if not all(0 <= v <= 1 for v in values[key]):
                raise SceneError(f"{label} values must be between 0 and 1")
        elif key == "position":
            values[key] = _numbers(value, 2, label)
        elif key == "pixels":
            values[key] = value
        else:
            values[key] = _number(value, label)
    if not 0 <= values.get("specularity", 0) <= 1:
        raise SceneError(f"{where}: specularity must be between 0 and 1")
    return kind(**values)


def _tables(data, key):
    entries = data.get(key, [])
    if not isinstance(entries, list):
        raise SceneError(f"write each entry of {key} under its own [[{key}]] heading")
    for number, entry in enumerate(entries, start=1):
        where = f"{key} #{number}"
        yield _table(entry, where), where


def _table(value, where):
    if not isinstance(value, dict):
        raise SceneError(f"{where} must be a table of settings")
    return value


def _check_keys(table, allowed, where):
    unknown = sorted(table.keys() - allowed)
    if unknown:
        raise SceneError(
            f"{where}: unknown setting '{unknown[0]}'. Known: {', '.join(sorted(allowed))}"
        )


def _number(value, label):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        raise SceneError(f"{label} must be a number")
    return float(value)


def _numbers(value, count, label):
    if not isinstance(value, list) or len(value) != count:
        raise SceneError(f"{label} must be a list of {count} numbers")
    return tuple(_number(v, label) for v in value)
