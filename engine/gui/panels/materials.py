"""The color and specularity of each object."""

import dearpygui.dearpygui as dpg

from engine.gui import style
from engine.gui.panels import BasePanel

ROW = 28
NONE = (0, 0, 0, 0)


class Panel(BasePanel):
    title = "Materials"
    order = 0

    def build(self, parent, width, height):
        self.canvas = dpg.add_drawlist(width, height, parent=parent)
        self.size = width, height
        self._draw()

    def update(self):
        if self.drawn is not self.app.scene:  # materials can change in a moving scene
            dpg.delete_item(self.canvas, children_only=True)
            self._draw()

    def _draw(self):
        self.drawn = self.app.scene
        canvas, (width, height) = self.canvas, self.size
        objects = self.app.scene.objects
        rows = max(1, int((height - 18) // ROW))
        shown = objects[: 2 * rows]
        column = width / 2
        for i, triangle in enumerate(shown):
            self._row(canvas, triangle.material, (i % 2) * column, (i // 2) * ROW, column)
        if len(objects) > len(shown):
            dpg.draw_text([0, height - 16], f"and {len(objects) - len(shown)} more",
                          color=style.MUTED, size=13, parent=canvas)

    def _row(self, canvas, material, x, y, column):
        dpg.draw_rectangle([x, y], [x + 18, y + 18], fill=style.rgb(material.color),
                           color=NONE, rounding=4, parent=canvas)
        left, right = x + 30, x + column - 50
        dpg.draw_rectangle([left, y + 6], [right, y + 12], fill=style.LINE,
                           color=NONE, rounding=3, parent=canvas)
        if material.specularity > 0:
            end = left + max(6, (right - left) * material.specularity)
            dpg.draw_rectangle([left, y + 6], [end, y + 12], fill=style.TEXT,
                               color=NONE, rounding=3, parent=canvas)
        dpg.draw_text([right + 10, y + 1], f"{material.specularity:.2f}",
                      color=style.MUTED, size=14, parent=canvas)
