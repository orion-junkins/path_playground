"""Draw the BRDF at the first surface that each pixel sees.

The rounded lobe shows where diffuse bounces go. A longer reach means a more
likely direction. The straight line is the mirror direction, followed to the
next surface. It lights up when it ends at a light, which is when a mirror
looks bright to the camera.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from core.brdf import reflect
from core.rays import Ray
from engine.directions import first_hit, from_angle
from engine.gui import style
from engine.gui.modes import BaseMode

SIZE = 0.07  # reach of the lobe of a fully diffuse surface
NONE = (0, 0, 0, 0)
FOUND_LIGHT = (255, 214, 120)
MOST = 64  # with more pixels than this, only some are drawn


class Mode(BaseMode):
    title = "BRDF at every pixel"
    order = 40
    toolbar_height = 36

    def __init__(self, app):
        super().__init__(app)
        self.only_selected = False

    def build_toolbar(self, parent, width):
        def pick(sender, on):
            def change():
                self.only_selected = on
                self.app.redraw()
            self.app.later(change)
        dpg.add_checkbox(label="Only the selected pixel", default_value=self.only_selected,
                         callback=pick, parent=parent)

    def draw(self, canvas, screen, side):
        pixels = self.app.scene.camera.pixels
        if not self.only_selected:
            for pixel in range(0, pixels, -(-pixels // MOST)):
                if pixel != self.app.pixel:
                    self._draw_pixel(canvas, screen, pixel, 0.45)
        self._draw_pixel(canvas, screen, self.app.pixel, 1.0)

    def _draw_pixel(self, canvas, screen, pixel, strength):
        ray, hit = first_hit(self.app.scene, pixel)
        if hit is None:
            return
        material = hit.material
        point = screen(hit.point)
        dpg.draw_line(screen(ray.origin), point, color=(*style.ACCENT, int(150 * strength**3)), parent=canvas)

        if material.specularity > 0:
            mirror = Ray(hit.point, reflect(ray.direction, hit.normal))
            other = self.app.scene.intersect(mirror)
            end = mirror.origin + mirror.direction * (other.distance if other else 2)
            bright = other is not None and other.emission.any()
            color = FOUND_LIGHT if bright else style.MUTED
            alpha = int(255 * strength * material.specularity * (1 if bright else 0.5))
            dpg.draw_line(point, screen(end), color=(*color, alpha), thickness=2 if bright else 1, parent=canvas)

        # The chance of a diffuse bounce goes with the cosine, which draws a circle.
        reach = SIZE * (1 - material.specularity)
        lobe = [screen(hit.point + reach * np.cos(np.radians(a)) * from_angle(a, hit.normal))
                for a in range(-90, 91, 10)]
        dpg.draw_polygon(lobe, color=(*style.TEXT, int(200 * strength)), fill=(*style.ACCENT, int(70 * strength)),
                         parent=canvas)
