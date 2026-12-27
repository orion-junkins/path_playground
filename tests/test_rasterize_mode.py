"""Step through the Rasterize mode without opening a window."""

import sys
import unittest
from pathlib import Path

import dearpygui.dearpygui as dpg
import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.rasterizer import rasterize
from engine.gui.window import App


class RasterizeMode(unittest.TestCase):
    def open(self, scene):
        dpg.create_context()
        self.addCleanup(dpg.destroy_context)
        app = App(ROOT / "scenes" / scene, ROOT / "core" / "algorithms" / "path_tracer.py")
        app._build()
        app._size = 1440, 900
        app.mode = app._modes["Rasterize"]
        app._load()
        app._renderer.current = None
        self.addCleanup(setattr, app._renderer, "current", None)
        return app, app.mode

    def finish(self, mode):
        mode._began = -np.inf  # as if enough time had passed

    def test_every_step_draws_and_the_last_one_has_the_image(self):
        for scene in ("08_overlap.toml", "09_crossing.toml", "04_crowded.toml"):
            app, mode = self.open(scene)
            self.assertEqual(len(mode.groups), 2 + 6 * len(app.scene.objects))
            for _ in mode.groups:
                app._key("right")
                for elapsed in (0.0, 0.3):  # while it moves
                    mode._began -= elapsed
                    app.redraw()
                self.finish(mode)
                mode.update()
                app._show_image()
                self.assertEqual(mode.error, "")
            self.assertEqual(mode.step.name, "Done")
            color, depth = rasterize(app.scene)
            np.testing.assert_array_equal(mode.buffers()[0], color)
            np.testing.assert_array_equal(mode.buffers()[1], depth)
            app._key("right")  # nothing comes after the end
            self.assertEqual(mode.step.name, "Done")
            dpg.destroy_context()

    def test_another_pixel_or_order_keeps_the_place(self):
        app, mode = self.open("08_overlap.toml")
        for _ in range(9):
            app._key("right")
        self.assertEqual((mode.step.name, mode.step.number), ("Project", 2))
        app._key("down")
        self.assertEqual((app.pixel, mode.index), (9, 8))
        mode._change(order_title="Near to far")
        self.assertEqual(mode.index, 8)
        app._key("left")
        self.assertEqual(mode.step.name, "Transform")
        mode.next_triangle()
        self.assertEqual((mode.step.name, mode.step.number), ("Transform", 3))
        mode.next_triangle()
        self.assertEqual(mode.step.name, "Done")

    def test_the_words_match_the_depth_test(self):
        app, mode = self.open("08_overlap.toml")
        mode._go(12, animate=False)
        self.assertEqual((mode.step.name, mode.step.number), ("Test", 2))
        app.select_pixel(2)
        self.assertIn("is less than infinity, so it is drawn", mode.caption()[1])
        app.select_pixel(5)
        self.assertIn("is not less than 0.51, so it is thrown away", mode.caption()[1])
        app.select_pixel(15)
        self.assertIn("does not cover", mode.caption()[1])


if __name__ == "__main__":
    unittest.main()
