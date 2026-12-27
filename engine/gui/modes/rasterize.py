"""Step through rasterization with a depth buffer, as core/rasterizer.py does it.

Each step has a name and fits one slide. The buffers are cleared once. Then every
triangle goes through the same six steps, and each of those is one function or
one line in core/rasterizer.py:

    Transform   to_camera_space
    Project     project
    Cull        faces_camera
    Cover       covered_pixels
    Depth       interpolate_depth
    Test        the depth test in draw_triangle

The column of cells in front of the camera is the image, and it shows the color
buffer. The depth buffer is drawn as bars above the image strip.
"""

from dataclasses import dataclass

import dearpygui.dearpygui as dpg
import numpy as np

from core.scene import unit_vector
from engine.color import light_to_screen
from engine.gui import style
from engine.gui.modes._steps import StepMode, ease
from engine.record_raster import FILE, record_raster

IMAGE = 0.2  # how far in front of the camera to draw the image
CELL = 0.02  # how thick to draw it
FAR = 2.0  # past the edge of the square
CONTROLS = 178  # height of the buttons and words
CHART_TOP, BARS = 22, 84  # the depth buffer: room for its title, and its height
WHITE = (1.0, 1.0, 1.0)
PASS, FAIL = (110, 215, 150), style.ERROR
NONE = (0, 0, 0, 0)

ORDERS = {"As in the file": "file", "Far to near": "far", "Near to far": "near"}
PIPELINE = ["Transform", "Project", "Cull", "Cover", "Depth", "Test"]
SECONDS = {"Transform": 0.9, "Project": 1.0, "Cull": 0.5, "Cover": 0.7, "Depth": 0.9, "Test": 1.2}


@dataclass
class Step:
    name: str
    slot: int
    seconds: float = 0.5
    draw: object = None  # the Draw it belongs to; None for the first and last step
    number: int = 0  # which triangle that is, from 1


class Mode(StepMode):
    title = "Rasterize"
    order = 12
    toolbar_height = CONTROLS + CHART_TOP + BARS + 14

    def __init__(self, app):
        super().__init__(app)
        self.draws = []
        self.order_title, self.depth_test = next(iter(ORDERS)), True
        self._showing = None
        self._chart = self._chips = None

    # ---- the steps -----------------------------------------------------------

    def source(self):
        return FILE

    def make_groups(self):
        self.draws = []
        self.draws = record_raster(self.app.scene, ORDERS[self.order_title], self.depth_test)
        steps = [Step("Clear", 0)]
        for number, draw in enumerate(self.draws, start=1):
            for name in PIPELINE:
                steps.append(Step(name, len(steps), SECONDS[name], draw, number))
        steps.append(Step("Done", len(steps)))
        return [[step] for step in steps]

    @property
    def step(self):
        return self.groups[self.index][0] if self.groups and self.index >= 0 else None

    def reset(self):
        # Selecting another pixel does not change the steps, so keep the place.
        if self._showing is not self.app.scene:
            self._showing = self.app.scene
            super().reset()
        self._show_words()

    def moved(self):
        self._showing = self.app.scene
        super().moved()

    def buttons(self):
        return {"Next triangle": self.next_triangle, "To the end": self.to_end}

    def next_triangle(self):
        """Go to where the next triangle starts, or to the end after the last one."""
        for step, in self.groups[self.index + 1:]:
            if step.name in (PIPELINE[0], "Done"):
                self._go(step.slot)
                return

    def to_end(self):
        self._go(len(self.groups) - 1)

    def _change(self, **settings):
        """Use other settings, but stay at the same step."""
        for name, value in settings.items():
            setattr(self, name, value)
        index = self.index
        self._load()
        self._go(min(index, len(self.groups) - 1), animate=False)

    # ---- the buffers at this moment ------------------------------------------

    def _tested(self, step):
        """The fragments of a Test step that have had their turn. They go one by one."""
        fragments = step.draw.fragments
        return fragments[: int(self.progress(step) * len(fragments) + 1e-9)]

    def buffers(self):
        """The color and depth of every pixel so far."""
        step = self.step
        if step is None or step.name == "Clear" or not self.draws:
            pixels = self.app.scene.camera.pixels
            return np.zeros((pixels, 3)), np.full(pixels, np.inf)
        if step.draw is None:
            return self.draws[-1].color_after, self.draws[-1].depth_after
        color, depth = step.draw.color_before.copy(), step.draw.depth_before.copy()
        if step.name == "Test":
            for fragment in self._tested(step):
                color[fragment.pixel] = step.draw.color_after[fragment.pixel]
                depth[fragment.pixel] = step.draw.depth_after[fragment.pixel]
        return color, depth

    def image(self):
        return self.buffers()[0], "The color buffer so far. No rays and no lights: each surface shows its own color."

    # ---- words ---------------------------------------------------------------

    def caption(self):
        step = self.step
        if step is None:
            return ("Rasterization asks each triangle: which pixels do you cover?",
                    "Press the right arrow key to start. Up and down select a pixel. Space plays.")
        sentence, details = getattr(self, f"_say_{step.name.lower()}")(step.draw)
        if step.draw:
            sentence = f"Triangle {step.number} of {len(self.draws)}. {sentence}"
        return sentence, details

    def _say_clear(self, draw):
        return ("Clear the buffers.", "Every pixel starts out black and infinitely far away.")

    def _say_transform(self, draw):
        return ("Where are its corners, as the camera sees them?",
                "Depth is how far ahead, height is how far up. In the code: to_camera_space")

    def _say_project(self, draw):
        return ("Project each corner onto the image.",
                "Divide its height by its depth. That is why far things look small. In the code: project")

    def _say_cull(self, draw):
        away = sum(not side.faces_camera for side in draw.sides)
        words = {0: "None of its sides face away.", 1: "One side faces away, so the triangle itself hides it."}
        return ("Drop the sides that face away.",
                words.get(away, f"{away} sides face away, so the triangle itself hides them.")
                + " In the code: faces_camera")

    def _say_cover(self, draw):
        count = len(draw.fragments)
        return (f"Which pixels does it cover? {_count(count, 'pixel')}.",
                "A pixel is covered if its center lies between the two ends of a side. In the code: covered_pixels")

    def _say_depth(self, draw):
        mine = self._selected(draw)
        example = (f"At pixel {mine.pixel} it is {mine.depth:.2f}." if mine else
                   "It does not cover the selected pixel.")
        return ("How far away is it at each of those pixels?",
                f"{example} Blend 1 / depth between the two ends. In the code: interpolate_depth")

    def _say_test(self, draw):
        if not self.depth_test:
            return ("No depth test: draw over whatever is there.",
                    "The triangle that is drawn last wins, even if it is further away.")
        mine, written = self._selected(draw), sum(f.written for f in draw.fragments)
        if mine is None:
            example = "It does not cover the selected pixel."
        else:
            old = draw.depth_before[mine.pixel]
            old = "infinity" if np.isinf(old) else f"{old:.2f}"
            example = (f"Pixel {mine.pixel}: {mine.depth:.2f} is less than {old}, so it is drawn." if mine.written else
                       f"Pixel {mine.pixel}: {mine.depth:.2f} is not less than {old}, so it is thrown away.")
        return (f"Is it nearer than what is there? Yes at {written} of {_count(len(draw.fragments), 'pixel')}.", example)

    def _say_done(self, draw):
        if self.depth_test:
            return ("Done. Every pixel shows the nearest surface.",
                    "Try another order. The image stays the same, because the depth buffer sorts it out.")
        return ("Done, without a depth test. Is the image right?",
                "Drawing from far to near is the painter's algorithm. It works until triangles cross.")

    def _selected(self, draw):
        """What the triangle has at the selected pixel, or None."""
        return next((f for f in draw.fragments if f.pixel == self.app.pixel), None)

    # ---- toolbar -------------------------------------------------------------

    def build_toolbar(self, parent, width):
        super().build_toolbar(parent, width)
        with dpg.group(horizontal=True, horizontal_spacing=12, parent=parent, pos=[0, 40]):
            dpg.add_text("Draw")
            dpg.add_combo(list(ORDERS), default_value=self.order_title, width=150,
                          callback=lambda sender, title: self.app.later(lambda: self._change(order_title=title)))
            dpg.add_checkbox(label="Depth test", default_value=self.depth_test,
                             callback=lambda sender, on: self.app.later(lambda: self._change(depth_test=on)))
        self._width = width
        # Dear PyGui ignores the position of a drawing, but not of a group around it.
        with dpg.group(parent=parent, pos=[0, 84]):
            self._chips = dpg.add_drawlist(width, 22)
        dpg.configure_item(self._caption, pos=[0, 112])
        dpg.configure_item(self._details, pos=[0, 134])
        with dpg.group(parent=parent, pos=[0, CONTROLS]):
            self._chart = dpg.add_drawlist(width, CHART_TOP + BARS + 4)

    def _draw_chips(self):
        """The names of the steps in a row, with the current one lit."""
        dpg.delete_item(self._chips, children_only=True)
        now = self.step.name if self.step else ""
        names = ["Clear", *PIPELINE, "Done"]
        wide = self._width / len(names)
        for i, name in enumerate(names):
            lit = name == now
            dpg.draw_rectangle([i * wide, 0], [(i + 1) * wide - 4, 22], rounding=5, color=NONE,
                               fill=style.ACCENT if lit else style.CARD, parent=self._chips)
            dpg.draw_text([i * wide + 5, 5], name, size=12, parent=self._chips,
                          color=style.BACKGROUND if lit else style.MUTED)

    def _draw_chart(self):
        """The depth buffer as bars, lined up with the pixels of the image strip."""
        chart, pixels = self._chart, self.app.scene.camera.pixels
        dpg.delete_item(chart, children_only=True)
        dpg.draw_text([0, 0], "Depth buffer", color=style.TEXT, size=16, parent=chart)
        dpg.draw_text([100, 2], "Low is near. A full, dark column is still infinitely far.",
                      color=style.MUTED, size=13, parent=chart)
        cell, bottom = self._width / pixels, CHART_TOP + BARS
        depths = [f.depth for draw in self.draws for f in draw.fragments]
        scale = BARS / (1.15 * max(depths, default=1.0))
        color, depth = self.buffers()
        colors = light_to_screen(color)
        for pixel in range(pixels):
            left, right = pixel * cell, (pixel + 1) * cell
            gap = min(1.0, cell / 8)
            empty = np.isinf(depth[pixel])
            top = CHART_TOP if empty else bottom - depth[pixel] * scale
            dpg.draw_rectangle([left + gap, top], [right - gap, bottom], color=NONE, parent=chart,
                               fill=style.CARD if empty else style.rgb(colors[pixel], 0.75))
            if not empty and cell > 26:
                dpg.draw_text([left + cell / 2 - 11, bottom - 16], f"{depth[pixel]:.2f}",
                              color=style.BACKGROUND, size=13, parent=chart)
        step = self.step
        if step and step.name in ("Depth", "Test"):
            tested = self._tested(step) if step.name == "Test" else []
            for fragment in step.draw.fragments:
                y = bottom - fragment.depth * scale
                mark = style.TEXT
                if any(fragment is f for f in tested):
                    mark = PASS if fragment.written else FAIL
                dpg.draw_line([fragment.pixel * cell + 1, y], [(fragment.pixel + 1) * cell - 1, y],
                              color=mark, thickness=3, parent=chart)
        left = self.app.pixel * cell
        dpg.draw_rectangle([left, CHART_TOP], [left + cell, bottom], color=style.ACCENT, thickness=2, parent=chart)

    # ---- drawing over the scene ----------------------------------------------

    def draw(self, canvas, screen, side):
        if self._chart and dpg.does_item_exist(self._chart):
            self._draw_chips()
            self._draw_chart()
        pen = _Pen(canvas, screen, self.app.scene.camera)
        pen.image(light_to_screen(self.buffers()[0]), self.app.pixel)
        step = self.step
        if step and step.draw:
            for draw in self.draws:
                if draw is not step.draw:
                    pen.fade(draw.triangle)
            getattr(self, f"_draw_{step.name.lower()}")(pen, step.draw, ease(self.progress(step)))
        elif step and step.name == "Done":
            for pixel, depth in enumerate(self.buffers()[1]):
                if np.isfinite(depth):
                    pen.line(pen.through(pixel + 0.5, IMAGE), pen.through(pixel + 0.5, depth), WHITE, 1, 0.45)
                    pen.dot(pen.through(pixel + 0.5, depth), 4, style.TEXT)

    def _draw_transform(self, pen, draw, t):
        pen.line(pen.point(0, 0), pen.point(FAR, 0), WHITE, 1, 0.5)
        for depth, height in draw.corners:
            along, up = min(2 * t, 1), max(2 * t - 1, 0)
            pen.line(pen.point(0, 0), pen.point(along * depth, 0), WHITE, 2, 0.6)
            pen.line(pen.point(depth, 0), pen.point(depth, up * height), WHITE, 2, 0.9)
            if t == 1:
                pen.dot(pen.point(depth, height), 5, style.TEXT)
                pen.text(pen.point(depth, height), f"depth {depth:.2f}, height {height:+.2f}", height > 0)

    def _draw_project(self, pen, draw, t):
        for side in draw.sides:
            for corner, place in zip((side.start, side.end), side.places):
                start, end = pen.point(*corner), pen.through(place, IMAGE)
                pen.line(start, start + t * (end - start), WHITE, 1.5, 0.8)
                pen.dot(start, 4, style.TEXT)
                if t == 1:
                    pen.dot(end, 5, style.TEXT)

    def _draw_cull(self, pen, draw, t):
        for side in draw.sides:
            if side.faces_camera:
                pen.side(side, 4 + 2 * t)
            else:
                pen.line(pen.point(*side.start), pen.point(*side.end), [c / 255 for c in FAIL], 3, 1 - 0.4 * t)
        self._ends(pen, draw)

    def _draw_cover(self, pen, draw, t):
        covered = {f.pixel for f in draw.fragments}
        for pixel in range(self.app.scene.camera.pixels):
            pen.dot(pen.through(pixel + 0.5, IMAGE), 2.5, style.MUTED)
            if pixel in covered:
                pen.line(pen.point(0, 0), pen.through(pixel + 0.5, IMAGE * t), WHITE, 1.5, 0.8)
                if t == 1:
                    pen.dot(pen.through(pixel + 0.5, IMAGE), 4, style.TEXT)
        self._front(pen, draw)
        self._ends(pen, draw)

    def _draw_depth(self, pen, draw, t):
        self._front(pen, draw)
        for fragment in draw.fragments:
            reach = IMAGE + t * (fragment.depth - IMAGE)
            pen.line(pen.point(0, 0), pen.through(fragment.pixel + 0.5, reach), WHITE, 1.5, 0.8)
            if t == 1:
                pen.dot(pen.through(fragment.pixel + 0.5, fragment.depth), 4, style.TEXT)
        mine = self._selected(draw)
        if mine and t == 1:  # depth is measured straight ahead, not along the line
            pen.line(pen.point(0, 0), pen.point(mine.depth, 0), WHITE, 3)
            at = pen.through(mine.pixel + 0.5, mine.depth)
            pen.line(pen.point(mine.depth, 0), at, WHITE, 1.5, 0.6)
            below = mine.pixel * 2 > self.app.scene.camera.pixels
            pen.text(pen.point((IMAGE + mine.depth) / 2, 0), f"depth {mine.depth:.2f}", above=below)

    def _draw_test(self, pen, draw, t):
        self._front(pen, draw)
        color, depth = self.buffers()
        colors = light_to_screen(color)
        tested = self._tested(self.step)
        for pixel in np.flatnonzero(np.isfinite(depth)):  # what the buffers hold now
            pen.dot(pen.through(pixel + 0.5, depth[pixel]), 5, style.rgb(colors[pixel]), style.TEXT)
        for fragment in draw.fragments:
            at = pen.through(fragment.pixel + 0.5, fragment.depth)
            done = any(fragment is f for f in tested)
            pen.line(pen.point(0, 0), at, WHITE, 1.5, 0.3 if done else 0.8)
            if not done:
                pen.dot(at, 4, style.TEXT)
            elif fragment.written:
                pen.dot(at, 6, PASS)
            else:
                pen.cross(at, FAIL)

    def _front(self, pen, draw):
        for side in draw.sides:
            if side.faces_camera:
                pen.side(side, 5)

    def _ends(self, pen, draw):
        for side in draw.sides:
            if side.faces_camera:
                for place in side.places:
                    pen.dot(pen.through(place, IMAGE), 5, style.TEXT)


class _Pen:
    """Draws at places given the way the camera sees them."""

    def __init__(self, canvas, screen, camera):
        self.canvas, self.screen, self.camera = canvas, screen, camera
        self.forward, self.up = unit_vector(camera.direction), unit_vector(camera.direction + 90)

    def point(self, depth, height):
        return np.array(self.camera.position) + depth * self.forward + height * self.up

    def through(self, place, depth):
        """The point at a depth that is seen at a place in the image, given in pixels."""
        half_height = np.tan(np.radians(self.camera.fov / 2))
        return self.point(depth, depth * half_height * (1 - 2 * place / self.camera.pixels))

    def line(self, a, b, color, thickness, alpha=1.0):
        dpg.draw_line(self.screen(a), self.screen(b), color=style.rgb(color, alpha),
                      thickness=thickness, parent=self.canvas)

    def dot(self, at, radius, color, rim=NONE):
        dpg.draw_circle(self.screen(at), radius, fill=color, color=rim, parent=self.canvas)

    def cross(self, at, color):
        x, y = self.screen(at)
        for tilt in (6, -6):
            dpg.draw_line([x - 6, y - tilt], [x + 6, y + tilt], color=color, thickness=3, parent=self.canvas)

    def text(self, at, words, above):
        x, y = self.screen(at)
        dpg.draw_text([x + 6, y - 22 if above else y + 8], words, color=style.TEXT, size=15, parent=self.canvas)

    def side(self, side, thickness):
        self.line(self.point(*side.start), self.point(*side.end), WHITE, thickness)

    def fade(self, triangle):
        """Push a triangle into the background."""
        dpg.draw_triangle(*[self.screen(v) for v in triangle.vertices], fill=(*style.SCENE, 185),
                          color=(*style.SCENE, 185), thickness=4, parent=self.canvas)

    def image(self, colors, selected):
        """The row of pixels, as cells in front of the camera."""
        def cell(pixel, **paint):
            corners = [self.through(pixel, IMAGE), self.through(pixel + 1, IMAGE)]
            back = CELL * self.forward
            quad = [corners[0] - back, corners[1] - back, corners[1], corners[0]]
            dpg.draw_quad(*[self.screen(p) for p in quad], parent=self.canvas, **paint)
        outline = style.MUTED if len(colors) <= 32 else NONE
        for pixel, color in enumerate(colors):
            cell(pixel, fill=style.rgb(color), color=outline)
        cell(selected, color=style.ACCENT, thickness=2)


def _count(number, thing):
    return f"{number} {thing}" + ("" if number == 1 else "s")
