"""Race the path tracers: the same scene, the same time, side by side.

Every path tracer gets an equal share of the time. That is fairer than an equal
number of samples, because the samples of some algorithms take longer.
"""

import threading
import time

import dearpygui.dearpygui as dpg
import numpy as np

from engine.color import light_to_screen
from engine.gui import style
from engine.gui.panels import BasePanel
from engine.render import AlgorithmError, Render, algorithm_files, load_algorithm

SLICE = 0.02  # seconds that each algorithm works before the next one has its turn
NAME = 190
NOTE = 120
NONE = (0, 0, 0, 0)


class Panel(BasePanel):
    title = "Compare path tracers"
    order = 40

    def __init__(self, app):
        super().__init__(app)
        self.renders = {}
        self.scene = None
        self.seen = 0.0  # when this panel was last on screen
        self.worker = None

    def build(self, parent, width, height):
        self._restart()
        self.canvas = dpg.add_drawlist(width, height, parent=parent)
        row = min(34, height / max(len(self.renders), 1))
        left, right = NAME, width - NOTE
        cell = (right - left) / self.scene.camera.pixels
        self.cells, self.notes = {}, {}
        for i, name in enumerate(self.renders):
            y = i * row
            dpg.draw_text([0, y + row / 2 - 8], name, color=style.TEXT, size=13, parent=self.canvas)
            self.cells[name] = [
                dpg.draw_rectangle([left + p * cell, y + 1], [left + (p + 1) * cell, y + row - 2],
                                   fill=(0, 0, 0), color=NONE, parent=self.canvas)
                for p in range(self.scene.camera.pixels)
            ]
            self.notes[name] = dpg.draw_text([right + 10, y + row / 2 - 8], "", color=style.MUTED,
                                             size=13, parent=self.canvas)

    def _restart(self):
        self.scene = self.app.scene
        self.renders = {}
        for path in algorithm_files(self.app.algorithm_path.parent):
            if path.stem.startswith("path_tracer"):
                try:
                    self.renders[path.stem] = Render(path, load_algorithm(path), self.scene, self.app.subpixel)
                except AlgorithmError:
                    pass  # picking it in the Algorithm menu shows what is wrong

    def update(self):
        if self.scene is not self.app.scene:  # a moving scene went to its next frame
            self._restart()
        self.seen = time.monotonic()
        if self.worker is None or not self.worker.is_alive():
            self.worker = threading.Thread(target=self._work, daemon=True)
            self.worker.start()
        for name, render in self.renders.items():
            for cell, color in zip(self.cells[name], light_to_screen(render.image)):
                dpg.configure_item(cell, fill=style.rgb(color))
            dpg.configure_item(self.notes[name], text=render.error and "has an error" or self._note(render))

    def _note(self, render):
        if render.samples < 2 or not render.image.any():
            return "still black"
        error = np.sqrt(render.variance / render.samples).mean() / render.image.mean()
        return f"noise {100 * error:.1f}%"

    def _work(self):
        """Take turns, and stop once the panel is no longer on screen."""
        while time.monotonic() - self.seen < 1:
            busy = [render for render in list(self.renders.values()) if not render.finished]
            if not busy:
                time.sleep(0.05)
            for render in busy:
                stop = time.monotonic() + SLICE
                while time.monotonic() < stop and not render.finished:
                    render.add_sample()
