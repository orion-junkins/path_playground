"""What the ray modes share: turning recorded paths into stages, and playing them.

engine/record.py gives a path as a list of steps. Here each step becomes one or
two Stages, the things that one press of the arrow key shows:

    trace   a ray travels to whatever it hits
    shadow  a ray checks whether a light can be seen
    lobe    the distribution of directions appears at the hit
    sample  one direction is picked from it
    end     the light, if any, travels back to the camera

Each stage has a slot, its place on the timeline. In the single ray mode every
stage has its own slot. In the all rays mode, matching stages of different paths
share one, so that all of the rays move together.
"""

from dataclasses import dataclass

import dearpygui.dearpygui as dpg
import numpy as np

from core.brdf import diffuse_pdf, reflect
from core.scene import Material
from engine.color import light_to_screen
from engine.directions import from_angle, to_angle
from engine.gui import style
from engine.gui.modes._steps import StepMode, ease
from engine.record import Sampled, record_path

LEAVES = 1.5  # how far to draw a ray that hits nothing: past the edge of the square
SHADOW = (255, 200, 90)
NONE = (0, 0, 0, 0)
SECONDS = {"lobe": 0.5, "sample": 0.9, "end": 1.0}  # rays depend on their length


@dataclass
class Stage:
    kind: str
    bounce: int  # how many surfaces the path had bounced off before this
    step: object  # the Traced or Sampled it shows, or the whole Path for "end"
    start: np.ndarray = None
    end: np.ndarray = None  # where the ray of a trace or shadow stops
    hit: object = None  # what it hits there
    slot: int = 0

    @property
    def seconds(self):
        if self.kind in SECONDS:
            return SECONDS[self.kind]
        return 0.35 + 0.9 * min(np.linalg.norm(self.end - self.start), 1.0)


def stages_of(path, scene):
    """The stages of one recorded path, in order."""
    stages, bounce = [], 0
    for step in path.steps:
        if isinstance(step, Sampled):
            stages += [Stage("lobe", bounce, step), Stage("sample", bounce, step)]
            continue
        hit, kind = step.hit, "trace"
        if step.kind == "shadow":
            # Algorithms test visibility in different ways, so look again at what is there.
            hit, kind = scene.intersect(step.ray), "shadow"
        elif step.kind == "bounce":
            bounce += 1
        origin = np.asarray(step.ray.origin, dtype=float)
        end = origin + LEAVES * step.ray.direction if hit is None else hit.point
        stages.append(Stage(kind, bounce, step, origin, end, hit))
    stages.append(Stage("end", bounce, path))
    return stages


def line_up(paths):
    """Give matching stages of several paths the same slot. Returns the groups.

    Stages match if they are the same kind, at the same bounce. Shadow rays from
    one point go out together, however many there are. All paths end together, in
    the last slot.
    """
    places, groups = {}, {}
    for stages in paths:
        seen, place, bounce = {}, 0, 0
        for stage in stages:
            if stage.bounce != bounce:
                bounce, place = stage.bounce, 0
            count = seen.get((bounce, stage.kind), 0)
            if stage.kind != "shadow" or not count:
                count = seen[bounce, stage.kind] = count + 1
                place += 1
            ended = stage.kind == "end"
            key = (np.inf, "end", 1) if ended else (bounce, stage.kind, count)
            places[key] = max(places.get(key, 0), place)
            groups.setdefault(key, []).append(stage)
    ordered = [groups[k] for k in sorted(groups, key=lambda k: (k[0], places[k], k[1], k[2]))]
    for slot, group in enumerate(ordered):
        for stage in group:
            stage.slot = slot
    return ordered


def mirror_chance(step):
    """The chance that the direction came from a mirror rather than a diffuse surface."""
    if step.function in ("sample_brdf", "sample_uniform") and step.material is not None:
        return step.material.specularity
    return 0.0


def diffuse_chance(step, direction):
    """How likely a diffuse bounce in this direction was, per radian."""
    if step.function == "sample_uniform":
        return (1 - mirror_chance(step)) / np.pi
    return diffuse_pdf(Material(specularity=mirror_chance(step)), direction, step.normal)


def sees_light(stage):
    """True if a shadow ray got to a light."""
    return stage.hit is not None and stage.hit.material is None and stage.hit.emission.max() > 0


def took_mirror(step):
    return mirror_chance(step) > 0 and np.allclose(
        step.direction, reflect(step.incoming, step.normal))


class PathMode(StepMode):
    """Plays paths stage by stage. The two ray modes say which paths, and the words."""

    new_label = "New path"
    play_labels = "Play rays", "Pause rays"

    def __init__(self, app):
        super().__init__(app)
        self.seed = 0
        self.paths = []

    def record(self):
        """Return a list of recorded Paths for self.seed. For each mode to fill in."""
        raise NotImplementedError

    def make_groups(self):
        self.paths = []
        self.paths = [stages_of(p, self.app.scene) for p in self.record()]
        return line_up(self.paths)

    def reset(self):
        self.seed = 0
        super().reset()

    def at_end(self):
        self.new_paths()

    def back(self):
        if self.index > 0 or (self.index == 0 and self.seed == 0):
            self._go(self.index - 1, animate=False)
        elif self.seed > 0:
            self.seed -= 1
            self._load()
            self._go(len(self.groups) - 1, animate=False)

    def new_paths(self):
        self.seed += 1
        self._load(index=0)

    def buttons(self):
        return {self.new_label: self.new_paths}


class PathArtist:
    """Draws the stages of a path. `size` is the length of a full lobe in the scene."""

    def __init__(self, canvas, screen, size, thickness, alpha=1.0):
        self.canvas, self.screen = canvas, screen
        self.size, self.thickness, self.alpha = size, thickness, alpha

    def path(self, stages, progress, now):
        """Draw every stage that has begun. Those at the slot `now` stand out."""
        for stage in stages:
            t = progress(stage)
            if t <= 0:
                continue
            if stage.kind == "trace":
                self._trace(stage, t)
            elif stage.kind == "shadow":
                self._shadow(stage, t, 1.0 if stage.slot == now else 0.45)
            elif stage.kind == "end":
                self._light_returns(stages, t)
            elif stage.kind == "lobe":
                picking = stage.slot == now or stage.slot + 1 == now
                self._lobe(stage.step, ease(t), 1.0 if picking else 0.3)
            elif stage.slot == now:
                self._pick(stage.step, t)

    def _trace(self, stage, t):
        tip = stage.start + ease(t) * (stage.end - stage.start)
        self._line(stage.start, tip, _tint(stage.step.throughput), self.thickness)
        if t < 1 or stage.hit is not None:
            self._dot(tip, _tint(stage.step.throughput), self.thickness * 1.6)

    def _shadow(self, stage, t, fade):
        tip = stage.start + ease(t) * (stage.end - stage.start)
        blocked = t == 1 and stage.hit is not None and stage.hit.material is not None
        length, dash = np.linalg.norm(tip - stage.start), 0.012
        color = tuple(c / 255 for c in SHADOW)
        for at in np.arange(0, length, 2 * dash):
            a = stage.start + at * stage.step.ray.direction
            b = stage.start + min(at + dash, length) * stage.step.ray.direction
            self._line(a, b, color, self.thickness * 0.7, fade)
        if blocked:
            for corner in ((0.008, 0.008), (0.008, -0.008)):
                self._line(tip - corner, tip + corner, color, self.thickness * 0.8, fade)

    def _lobe(self, step, t, fade):
        """The distribution of directions. Longer in a direction means likelier.

        The diffuse part is drawn relative to the peak of the cosine distribution,
        which is 1 / 2. The mirror part is a single direction, so it is a line, as
        long as the chance of picking it.
        """
        mirror = mirror_chance(step)
        self._line(step.point, step.point + 1.15 * self.size * t * step.normal, (1, 1, 1), 1, 0.25 * fade)
        accent = tuple(c / 255 for c in style.ACCENT)
        if mirror < 1:
            ways = [from_angle(angle, step.normal) for angle in range(-90, 91, 5)]
            outline = [step.point + self.size * t * diffuse_chance(step, way) / 0.5 * way for way in ways]
            points = [self.screen(p) for p in [step.point, *outline, step.point]]
            dpg.draw_polygon(
                points, fill=style.rgb(accent, 0.25 * fade * self.alpha),
                color=style.rgb((1, 1, 1), 0.8 * fade * self.alpha),
                thickness=max(1, self.thickness * 0.5), parent=self.canvas,
            )
        if mirror > 0:
            way = reflect(step.incoming, step.normal)
            self._line(step.point, step.point + mirror * self.size * t * way, accent, self.thickness * 1.4, fade)

    def _pick(self, step, t):
        """A needle swings over the surface and settles on the direction."""
        target = to_angle(step.direction, step.normal)
        swing = 75 * (1 - t) ** 1.5 * np.sin(16 * (1 - t))
        way = from_angle(np.clip(target + swing, -90, 90), step.normal)
        tip = step.point + 1.25 * self.size * way
        self._line(step.point, tip, (1, 1, 1), self.thickness * 0.9)
        side = np.array([-way[1], way[0]])
        head = 0.1 * self.size
        dpg.draw_triangle(
            *[self.screen(p) for p in (tip + 1.5 * head * way, tip + head * side, tip - head * side)],
            fill=style.rgb((1, 1, 1), self.alpha), color=NONE, parent=self.canvas,
        )

    def _light_returns(self, stages, t):
        """Light runs back along the path to the camera, from everywhere it was found."""
        path = stages[-1].step
        if path.radiance.max() <= 0:
            return
        rays = [s for s in stages if s.kind == "trace"]
        routes = []
        for stage in stages:
            if stage.kind == "shadow" and sees_light(stage):
                if rays[stage.bounce].hit.material.specularity < 1:  # a perfect mirror reflects none
                    routes.append(rays[:stage.bounce + 1] + [stage])
        if path.counted or not routes:
            routes.append(rays)
        for route in routes:
            self._pulse(route, _tint(path.radiance), t)

    def _pulse(self, rays, color, t):
        lengths = [np.linalg.norm(s.end - s.start) for s in rays]
        left = ease(t) * sum(lengths)
        for stage, length in zip(reversed(rays), reversed(lengths)):
            if left <= 0:
                break
            to = stage.end + min(left / length, 1) * (stage.start - stage.end)
            self._line(stage.end, to, color, self.thickness * 4, 0.3)
            self._line(stage.end, to, color, self.thickness * 1.8)
            left -= length

    def _line(self, a, b, color, thickness, fade=1.0):
        dpg.draw_line(self.screen(a), self.screen(b), color=style.rgb(color, fade * self.alpha),
                      thickness=thickness, parent=self.canvas)

    def _dot(self, at, color, radius):
        dpg.draw_circle(self.screen(at), radius, fill=style.rgb(color, self.alpha),
                        color=NONE, parent=self.canvas)


def record_paths(app, pixels, seed):
    """One path for each pixel. A pixel gets the same path in both ray modes."""
    # The pixel is part of the seed. Otherwise all paths would make the same choices.
    return [record_path(app.algorithm_path, app.scene, p, [seed, p], app.subpixel) for p in pixels]


def _tint(light):
    """The color of some light, at full brightness so that it can be seen."""
    light = np.asarray(light, dtype=float)
    return light_to_screen(light / light.max()) if light.max() > 0 else np.full(3, 0.5)
