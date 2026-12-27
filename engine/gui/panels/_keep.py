"""A "keep this curve" button, for comparing one algorithm with another.

Press it, then pick another algorithm: the old curve stays behind the new one.
"""

import dearpygui.dearpygui as dpg

from engine.gui import style
from engine.gui.panels import BasePanel


class KeepPanel(BasePanel):
    """Override `curves` to return the data to keep. It ends up in `self.kept`."""

    BAR = 34  # height of the row with the button

    def __init__(self, app):
        super().__init__(app)
        self.kept = None
        self.kept_name = ""
        self._kept_for = None  # a kept curve only makes sense for the same scene

    def curves(self):
        raise NotImplementedError

    def build_bar(self, parent):
        if self._kept_for != self._subject():
            self.kept = None
        with dpg.group(horizontal=True, horizontal_spacing=10, parent=parent):
            self.button = dpg.add_button(
                label=self._label(), width=120, callback=lambda: self.app.later(self._toggle)
            )
            self.note = dpg.add_text("", color=style.MUTED)

    def _subject(self):
        return self.app.scene_path, self.app.scene.camera.pixels

    def _label(self):
        return "Forget curve" if self.kept else "Keep curve"

    def _toggle(self):
        if self.kept:
            self.kept = None
        elif self.app.render and self.app.render.samples > 1:
            self.kept = self.curves()
            self.kept_name = f"{self.app.algorithm_path.stem} (kept)"
            self._kept_for = self._subject()
        dpg.set_item_label(self.button, self._label())
        self.update()
