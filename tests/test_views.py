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

    def press(self, app, item, value=None):
        """Do what Dear PyGui does when a widget is used, then what the main loop does."""
        if value is not None:
            dpg.set_value(item, value)
        callback = dpg.get_item_callback(item)
        callback(*(item, value)[: callback.__code__.co_argcount])
        while not app._todo.empty():
            app._todo.get()()

    def test_controls_of_the_brdf_views(self):
        app = self.open("03_scattered.toml")
        panel = app._panel_kinds["BRDF: where rays go"](app)
        app._panels = [panel, app._panel_kinds["Empty"](app)]
        app.mode = app._modes["BRDF at every pixel"]
        app._layout()
        self.check(app)

        self.press(app, panel.shiny, 0.75)
        self.press(app, panel.angle, 50)
        self.assertEqual(panel.counter.material.specularity, 0.75)
        self.assertAlmostEqual(panel.counter.incoming[1], -0.6428, places=3)
        controls = dpg.get_item_children(dpg.get_item_parent(panel.shiny), 1)
        menu = next(c for c in controls if dpg.get_item_type(c).endswith("mvCombo"))
        self.press(app, menu, "sample_uniform")
        self.assertEqual(panel.counter.sampler.__name__, "sample_uniform")

        checkbox = dpg.get_item_children("toolbar", 1)[0]
        self.press(app, checkbox, True)
        self.assertTrue(app.mode.only_selected)

    def test_a_kept_curve_belongs_to_its_scene(self):
        app = self.open("03_scattered.toml")
        panel = app._panel_kinds["One pixel: error"](app)
        app._panels = [panel, app._panel_kinds["Empty"](app)]
        app._layout()
        self.check(app)
        first = app.render
        self.press(app, panel.button)
        app._pick_algorithm(None, "path_tracer_2_nee.py")
        app._todo.get()()
        self.assertIsNot(app.render, first)
        self.assertIs(panel.kept, first)
        self.check(app)
        app._pick_scene(None, "02_trio.toml")
        app._todo.get()()
        self.assertIsNone(panel.kept)
        self.check(app)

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
