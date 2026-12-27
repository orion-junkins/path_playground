"""Draw the rendered image as a strip, with a marker for the selected pixel."""

import dearpygui.dearpygui as dpg

from engine.color import light_to_screen
from engine.gui import style

TOP = 44  # where the strip starts, below the heading
STRIP = 64
HEIGHT = TOP + STRIP + 30
NONE = (0, 0, 0, 0)


class ImageStrip:
    """Draws into a drawlist of HEIGHT. The image starts black."""

    def __init__(self, canvas, pixels, width):
        self.pixels, self.width = pixels, width
        self.cell = width / pixels
        dpg.draw_text([0, 0], "Rendered image", color=style.TEXT, size=16, parent=canvas)
        self.note = dpg.draw_text([0, 21], "", color=style.MUTED, size=13, parent=canvas)
        self.cells = [
            dpg.draw_rectangle(
                [i * self.cell, TOP], [(i + 1) * self.cell, TOP + STRIP],
                fill=(0, 0, 0), color=NONE, parent=canvas,
            )
            for i in range(pixels)
        ]
        bottom = TOP + STRIP
        dpg.draw_rectangle([0, TOP], [width, bottom], color=style.LINE, parent=canvas)
        dpg.draw_text([0, bottom + 12], "top of view", color=style.MUTED, size=13, parent=canvas)
        dpg.draw_text([width - 69, bottom + 12], "bottom of view", color=style.MUTED, size=13, parent=canvas)
        self.outline = dpg.draw_rectangle([0, 0], [0, 0], color=style.ACCENT, thickness=2, parent=canvas)
        self.arrow = dpg.draw_triangle([0, 0], [0, 0], [0, 0], fill=style.ACCENT, color=style.ACCENT, parent=canvas)

    def show(self, image, note, is_error=False):
        for cell, color in zip(self.cells, light_to_screen(image)):
            dpg.configure_item(cell, fill=style.rgb(color))
        dpg.configure_item(self.note, text=note, color=style.ERROR if is_error else style.MUTED)

    def select(self, pixel):
        left, right = pixel * self.cell, (pixel + 1) * self.cell
        middle, bottom = (left + right) / 2, TOP + STRIP
        dpg.configure_item(self.outline, pmin=[left, TOP], pmax=[right, bottom])
        dpg.configure_item(self.arrow, p1=[middle, bottom + 3], p2=[middle + 5, bottom + 10],
                           p3=[middle - 5, bottom + 10])

    def pixel_at(self, x, y):
        """The pixel at a position in the drawing, or None outside the strip."""
        if TOP <= y <= TOP + STRIP + 10 and 0 <= x < self.width:
            return int(x / self.cell)
        return None
