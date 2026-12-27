"""The rendering equation at one point, as three small graphs.

In 2D, all of the directions above a surface fit on one line, from -90 to 90
degrees. So the integral that a renderer solves can be drawn as it is:

    light that arrives  x  share that is reflected (BRDF * cos)  =  light to the viewer

The area under the last graph is the brightness of the pixel. Only light that
comes straight from a light source is shown, not light from other objects.

The two lower graphs are scaled so that this surface fills them. A mirror sends
all of its light one way, which has no height on a graph. It is drawn as a
white line that is as tall as the surface is specular.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.directions import direct_light, first_hit, look_around
from engine.gui import style
from engine.gui.charts import BLUE, GREEN, ORANGE
from engine.gui.panels import BasePanel

NONE = (0, 0, 0, 0)
LABEL = 150  # room for the names of the graphs
BOTTOM = 18  # room for the angles
TOP = 26


class Panel(BasePanel):
    title = "One point: light x BRDF"
    order = 31

    def build(self, parent, width, height):
        self.size = width, height
        self.canvas = dpg.add_drawlist(width, height, parent=parent)
        self.shown = None

    def update(self):
        shown = self.app.scene, self.app.pixel
        if self.shown and self.shown[0] is shown[0] and self.shown[1] == shown[1]:
            return
        self.shown = shown
        dpg.delete_item(self.canvas, children_only=True)
        ray, hit = first_hit(*shown)
        if hit is None:
            self._text(0, 0, f"Pixel {self.app.pixel} does not see an object. Click another one.")
            return
        self._draw(hit, *direct_light(self.app.scene, ray, hit))

    def _draw(self, hit, angles, arriving, share, mirror):
        width, height = self.size
        row = (height - TOP - BOTTOM) / 3
        step = np.radians(angles[1] - angles[0])
        product = arriving * share
        angle, mirror_light, mirror_share = mirror
        diffuse, shiny = product.sum() * step, mirror_light * mirror_share
        self._text(0, 0, f"Pixel {self.app.pixel}, direct light: {diffuse:.3f} diffuse + {shiny:.3f} mirror "
                         f"= {diffuse + shiny:.3f}")

        brightest = max([light.emission.mean() for light in self.app.scene.lights], default=1) or 1
        most = share.max() or 1  # 0 for a perfect mirror
        rows = (
            ("light that arrives", BLUE, arriving / brightest, None),
            ("x share reflected", GREEN, share / most, hit.material.specularity),
            ("= light to the viewer", ORANGE, product / (most * brightest),
             hit.material.specularity * mirror_light / brightest),
        )
        for i, (label, color, values, spike) in enumerate(rows):
            floor = TOP + (i + 1) * row - 6
            tall = row - 12
            self._text(0, floor - tall / 2 - 8, label)
            self._area(values, floor, tall, color)
            if spike:
                x = self._x(angle)
                dpg.draw_line([x, floor], [x, floor - tall * min(spike, 1)], color=style.TEXT, thickness=3, parent=self.canvas)
        self._view_strip(hit, angles, TOP + row - 6)
        for tick in (-90, -45, 0, 45, 90):
            self._text(self._x(tick) - (0 if tick == -90 else 24 if tick == 90 else 10), height - BOTTOM + 2, f"{tick}°")

    def _view_strip(self, hit, angles, y):
        """What the point sees in each direction, as a thin 1D picture of its own."""
        coarse = angles[1::3]
        half = (coarse[1] - coarse[0]) / 2
        for angle, other in zip(coarse, look_around(self.app.scene, hit, coarse)):
            if other is None:
                continue
            color = other.material.color if other.material else (1, 1, 1) if other.emission.any() else (0, 0, 0)
            dpg.draw_rectangle([self._x(angle - half), y + 1], [self._x(angle + half), y + 6],
                               fill=style.rgb(color), color=NONE, parent=self.canvas)

    def _x(self, angle):
        return LABEL + (angle + 90) / 180 * (self.size[0] - LABEL)

    def _area(self, values, floor, tall, color):
        left, right = self._x(-90), self._x(90)
        cell = (right - left) / len(values)
        for i, value in enumerate(np.clip(values, 0, 1)):
            if value > 0:
                dpg.draw_rectangle([left + i * cell, floor - value * tall], [left + (i + 1) * cell, floor],
                                   fill=color, color=NONE, parent=self.canvas)
        dpg.draw_line([left, floor], [right, floor], color=style.LINE, parent=self.canvas)

    def _text(self, x, y, text):
        dpg.draw_text([x, y], text, color=style.MUTED, size=13, parent=self.canvas)
