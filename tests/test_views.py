"""Build and update every panel and mode without opening a window."""

import sys
import unittest
from pathlib import Path

import dearpygui.dearpygui as dpg

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from engine.gui.window import App


class Views(unittest.TestCase):
    def setUp(self):
        dpg.create_context()
        self.addCleanup(dpg.destroy_context)

    def open(self, scene):
        app = App(ROOT / "scenes" / scene, ROOT / "core" / "algorithms" / "path_tracer.py")
        app._build()
        app._size = 1440, 900
        app._load()
        app._renderer.current = None  # samples are added here instead, so nothing is left to chance
        self.addCleanup(setattr, app._renderer, "current", None)
        return app

    def check(self, app):
        for _ in range(3):
            app.render.add_sample()
            app.mode.update()
            app.redraw()
            for panel in app._panels:
                panel.update()

    def test_every_panel_and_mode(self):
        for scene in ("03_scattered.toml", "06_moving.toml"):
            app = self.open(scene)
            for title, kind in app._panel_kinds.items():
                with self.subTest(scene=scene, panel=title):
                    app._panels = [kind(app), kind(app)]
                    app._layout()
                    for pixel in (0, 32):  # one that sees nothing, and one that sees an object
                        app.select_pixel(pixel)
                        self.check(app)
                    app.playback.go_to(1)
                    self.check(app)
            for title, mode in app._modes.items():
                with self.subTest(scene=scene, mode=title):
                    app.mode = mode
                    mode.reset()
                    app._layout()
                    for pixel in (0, 32):
                        app.select_pixel(pixel)
                        self.check(app)
            dpg.destroy_context()
            dpg.create_context()


if __name__ == "__main__":
    unittest.main()
