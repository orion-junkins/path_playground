"""Bounce rays off one surface, and see where they go.

Starts with the surface that the selected pixel sees. The sliders change it, so
students can try out other surfaces and angles.

    blue    where the rays are sent (the probability of each direction)
    orange  how much light is reflected from there (BRDF * cos)

When the blue shape matches the orange one, all of the rays are about equally
useful. That is importance sampling.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from core.scene import Material
from engine.directions import BounceCounter, UP, brdf_samplers, first_hit, from_angle, to_angle
from engine.gui import style
from engine.gui.charts import BLUE, ORANGE
from engine.gui.panels import BasePanel

NONE = (0, 0, 0, 0)
CONTROLS = 190  # width of the column with the sliders
FIRST, MORE = 200, 40  # rays at the start, and with every update
ENOUGH = 20000
PEAK = 0.5  # the highest density of a diffuse bounce, which nearly fills the drawing


class Panel(BasePanel):
    title = "BRDF: where rays go"
    order = 30

    def build(self, parent, width, height):
        self.samplers = brdf_samplers()
        self.sampler = next(iter(self.samplers))
        later = self.app.later
        with dpg.group(horizontal=True, parent=parent):
            with dpg.group(width=CONTROLS):
                dpg.add_text("Specularity", color=style.MUTED)
                self.shiny = dpg.add_slider_float(max_value=1, format="%.2f", callback=lambda: later(self._restart))
                dpg.add_text("Angle of the viewer", color=style.MUTED)
                self.angle = dpg.add_slider_int(min_value=-85, max_value=85, callback=lambda: later(self._restart))
                if len(self.samplers) > 1:
                    dpg.add_combo(list(self.samplers), default_value=self.sampler,
                                  callback=lambda s, name: later(lambda: self._pick(name)))
                self.note = dpg.add_text("", color=style.MUTED)
            self.size = width - CONTROLS - 10, height
            self.canvas = dpg.add_drawlist(*self.size)
        self.surface = None
        self.counter = None

    def _pick(self, name):
        self.sampler = name
        self._restart()

    def _follow_pixel(self):
        """Take over the surface that the selected pixel sees, when that changes."""
        surface = self.app.scene, self.app.pixel
        if self.surface and self.surface[0] is surface[0] and self.surface[1] == surface[1]:
            return
        self.surface = surface
        ray, hit = first_hit(*surface)
        self.color = hit.material.color if hit else Material().color
        dpg.set_value(self.shiny, hit.material.specularity if hit else 0.3)
        dpg.set_value(self.angle, round(to_angle(-ray.direction, hit.normal)) if hit else -40)
        self._restart()

    def _restart(self):
        material = Material(self.color, dpg.get_value(self.shiny))
        self.counter = BounceCounter(self.samplers[self.sampler], material, dpg.get_value(self.angle))
        self.counter.add(FIRST)
        self._draw()

    def update(self):
        self._follow_pixel()
        if self.counter.total < ENOUGH:
            self.counter.add(MORE)
            self._draw()

    def _draw(self):
        counter, canvas = self.counter, self.canvas
        dpg.delete_item(canvas, children_only=True)
        dpg.set_value(self.note, f"{counter.total:,} rays\n{100 * counter.reflected:.0f}% of light reflected")
        width, height = self.size
        radius = max(20, min(height - 34, width / 2 - 8))
        middle = np.array([width / 2, height - 8])

        def at(angle, length):
            x, y = from_angle(angle, UP) * length * radius
            return [middle[0] + x, middle[1] - y]

        rays, light = counter.densities()
        scale = 0.9 / max(PEAK, rays.max(), light.max())
        edges = np.linspace(-90, 90, counter.BINS + 1)
        for start, end, density in zip(edges, edges[1:], rays * scale):
            dpg.draw_triangle(at(0, 0), at(start, density), at(end, density), fill=(*BLUE, 130),
                              color=NONE, parent=canvas)
        outline = [at(a, d) for a, d in zip((edges[1:] + edges[:-1]) / 2, light * scale)]
        dpg.draw_polyline([at(0, 0), *outline, at(0, 0)], color=ORANGE, thickness=2, parent=canvas)

        for angle in counter.latest[:3]:  # a few of the newest rays, so that it feels alive
            dpg.draw_line(at(angle, 0), at(angle, 1), color=(*style.TEXT, 70), parent=canvas)
        if counter.mirror_rays:
            mirror = to_angle(counter.mirror, UP)
            dpg.draw_line(at(0, 0), at(mirror, counter.mirror_rays / counter.total), color=BLUE,
                          thickness=7, parent=canvas)
            dpg.draw_line(at(0, 0), at(mirror, counter.mirror_light / counter.total), color=ORANGE,
                          thickness=2, parent=canvas)

        viewer = to_angle(-counter.incoming, UP)
        dpg.draw_arrow(at(viewer, 1), at(viewer, 0), color=style.MUTED, thickness=1.5, size=6, parent=canvas)
        dpg.draw_line(at(-90, 1.05), at(90, 1.05), color=style.TEXT, thickness=2, parent=canvas)
        for y, color, text in ((0, BLUE, "rays sent"), (16, ORANGE, "light reflected"), (32, style.MUTED, "to viewer")):
            dpg.draw_rectangle([0, y + 4], [9, y + 11], fill=color, color=NONE, parent=canvas)
            dpg.draw_text([14, y], text, color=style.MUTED, size=13, parent=canvas)
