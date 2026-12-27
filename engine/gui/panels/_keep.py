"""A "keep this curve" button, for comparing one algorithm with another.

Press it, then pick another algorithm: the old curve stays behind the new one.
"""

import dearpygui.dearpygui as dpg

from engine.gui import style
from engine.gui.panels import BasePanel


class KeepPanel(BasePanel):
    BAR = 34  # height of the row with the button

    def __init__(self, app):
        super().__init__(app)
        self._kept = None  # a Render, whose curves can be drawn for any pixel
        self._kept_name = ""
        self._kept_for = None

    @property
    def kept(self):
        """The Render that was kept, or None. It only counts for the same scene and frame."""
        return self._kept if self._kept_for == self._subject() else None

    @property
    def kept_label(self):
        return self._kept_name if self.kept else "##kept"  # ## hides it from the legend

    def build_bar(self, parent):
        with dpg.group(horizontal=True, horizontal_spacing=10, parent=parent):
            self.button = dpg.add_button(
                label=self._button_label(), width=120, callback=lambda: self.app.later(self._toggle)
            )
            self.note = dpg.add_text("", color=style.MUTED)

    def _subject(self):
        return self.app.scene_path, self.app.playback.frame, self.app.scene.camera.pixels

    def _button_label(self):
        return "Forget curve" if self.kept else "Keep curve"

    def _toggle(self):
        self._kept = None if self.kept else self.app.render
        self._kept_name = f"{self.app.algorithm_path.stem} (kept)"
        self._kept_for = self._subject() if self._kept else None
        dpg.set_item_label(self.button, self._button_label())
        self.update()
