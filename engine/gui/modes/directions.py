"""Look in every direction from the point that the selected pixel sees.

A bounce picks one of these rays. The bright ones reach a light, so they are the
only ones that directly add to the image. A small light catches few of them,
which is why a basic path tracer is noisy. Goes well with the panel
"One point: light x BRDF", which shows the same directions as a graph.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.directions import first_hit, from_angle, look_around
from engine.gui import style
from engine.gui.modes import BaseMode

COUNT = 90
FOUND_LIGHT = (255, 214, 120)


class Mode(BaseMode):
    title = "All directions from one point"
    order = 41
    toolbar_height = 36

    def build_toolbar(self, parent, width):
        self.note = dpg.add_text("", color=style.MUTED, parent=parent)

    def draw(self, canvas, screen, side):
        ray, hit = first_hit(self.app.scene, self.app.pixel)
        if hit is None:
            dpg.set_value(self.note, "This pixel does not see an object. Click another one.")
            return
        angles = (np.arange(COUNT) + 0.5) * 180 / COUNT - 90
        chance = np.cos(np.radians(angles))
        found = 0.0
        for angle, weight, other in zip(angles, chance, look_around(self.app.scene, hit, angles)):
            bright = other is not None and other.emission.any()
            found += weight * bright
            end = hit.point + from_angle(angle, hit.normal) * (other.distance if other else 2)
            # Fainter lines are directions that a diffuse bounce rarely picks.
            color = (*FOUND_LIGHT, int(90 + 165 * weight)) if bright else (*style.MUTED, int(110 * weight))
            dpg.draw_line(screen(hit.point), screen(end), color=color, thickness=2 if bright else 1, parent=canvas)
        dpg.draw_line(screen(ray.origin), screen(hit.point), color=style.ACCENT, thickness=2, parent=canvas)
        dpg.set_value(self.note, f"{100 * found / chance.sum():.0f}% of diffuse bounces from here go straight to a light")
