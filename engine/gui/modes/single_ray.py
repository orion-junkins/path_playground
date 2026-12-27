"""Follow one path from one pixel, a step at a time.

Right and left step through it, space plays it, and up and down change the pixel.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.gui import style
from engine.gui.modes._paths import (
    PathArtist, PathMode, mirror_chance, record_paths, sees_light, took_mirror,
)

TRIES = 1000  # how many paths to look through for one that finds light


class Mode(PathMode):
    title = "Single ray"
    order = 10
    _dark = False  # True after a search for light found none

    def record(self):
        return record_paths(self.app, [self.app.pixel], self.seed)

    def buttons(self):
        return {"Find light": self.find_light}

    def find_light(self):
        """Skip ahead to the next path that brings back light. Many do not."""
        before = self.seed
        try:
            for self.seed in range(before + 1, before + 1 + TRIES):
                if self.record()[0].radiance.max() > 0:
                    self._load(index=0)
                    return
        except Exception:
            self._load()  # shows the error
            return
        self.seed, self._dark = before, True
        self._show_words()
        self._dark = False

    def key(self, name):
        if name in ("up", "down"):
            self.app.select_pixel(self.app.pixel + (1 if name == "down" else -1))
            return True
        return super().key(name)

    def draw(self, canvas, screen, side):
        self._draw_pixel(canvas, screen)
        for stages in self.paths:
            PathArtist(canvas, screen, 0.15, 3).path(stages, self.progress, self.index)

    def _draw_pixel(self, canvas, screen):
        """The slice of the view that the pixel covers."""
        camera = self.app.scene.camera
        edges = [camera.ray(self.app.pixel, offset) for offset in (0, 1)]
        corners = [edges[0].origin] + [ray.origin + 3 * ray.direction for ray in edges]
        dpg.draw_triangle(*[screen(c) for c in corners], fill=(*style.ACCENT, 45),
                          color=(0, 0, 0, 0), parent=canvas)

    def caption(self):
        if self._dark:
            return f"None of the next {TRIES:,} paths from this pixel find light.", "Try another pixel."
        if self.index < 0:
            return (f"Pixel {self.app.pixel}. Press the right arrow key to send a ray.",
                    "Up and down change the pixel. Space plays.")
        stage = self.groups[self.index][0]
        return getattr(self, f"_say_{stage.kind}")(stage)

    def _say_trace(self, stage):
        what = ("It leaves the scene." if stage.hit is None else
                "It reaches the light!" if stage.hit.material is None else "It hits a surface.")
        start = "A ray leaves the camera." if stage.step.kind == "camera" else "Follow that direction."
        return f"{start} {what}", _carried(stage.step.throughput)

    def _say_shadow(self, stage):
        rays = self.groups[self.index]
        if len(rays) > 1:
            return (f"{len(rays)} shadow rays aim at the light. "
                    f"{sum(sees_light(s) for s in rays)} of them reach it.",
                    "The path itself does not go this way.")
        facing = np.dot(stage.step.ray.direction, self._normal(stage)) > 0
        answer = ("Yes." if sees_light(stage) else "No, it faces away." if not facing else
                  "No, the light faces away." if stage.hit is None or stage.hit.material is None else
                  "No, something is in the way.")
        return (f"Can this point see the light? {answer}",
                "This is a shadow ray. The path itself does not go this way.")

    def _normal(self, stage):
        """The normal of the surface that a shadow ray starts from."""
        return next(s.hit.normal for s in self.paths[0] if s.kind == "trace" and s.bounce == stage.bounce)

    def _say_lobe(self, stage):
        mirror = mirror_chance(stage.step)
        kind = ("a mirror" if mirror == 1 else "diffuse" if mirror == 0 else
                f"{mirror:.0%} mirror and {1 - mirror:.0%} diffuse")
        return (f"Where could it go next? This surface is {kind}.",
                "The further the shape reaches in a direction, the likelier that direction is.")

    def _say_sample(self, stage):
        sentence = "Pick one direction at random."
        if 0 < mirror_chance(stage.step) < 1:
            sentence += " This time: " + ("the mirror." if took_mirror(stage.step) else "diffuse.")
        weight = stage.step.weight
        return sentence, "" if weight is None else f"The surface reflects {_numbers(weight)} (red, green, blue)."

    def _say_end(self, stage):
        path = stage.step
        found = path.radiance.max() > 0
        if found:
            return ("What the path gathered travels back along it to the camera.",
                    f"This sample is {_numbers(path.radiance)}. The pixel is the average of many.")
        if path.radiance.min() < 0:
            return ("This sample is negative, to make up for others that are too bright.",
                    f"It is {_numbers(path.radiance)}. The pixel is the average of many.")
        why = {"escaped": "The path left the scene", "light": "The path ended at a light",
               "stopped": "The algorithm stopped the path here"}[path.ending]
        return (f"{why}, so this sample is black.",
                "The pixel is the average of many. Press right for another path.")


def _numbers(light):
    return "  ".join(f"{value:.2f}" for value in np.asarray(light))


def _carried(throughput):
    return f"Any light it finds now is multiplied by {_numbers(throughput)}"
