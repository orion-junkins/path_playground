"""Check the timeline behind the ray animations. No window is opened.

    python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from core.brdf import reflect
from engine.gui.modes._paths import line_up, record_paths, stages_of
from engine.record import record_path
from engine.render import algorithm_files
from engine.scene_file import load_scene

SCENE = load_scene(ROOT / "scenes" / "04_crowded.toml")
ALGORITHMS = algorithm_files(ROOT / "core" / "algorithms")


def stages(algorithm, pixel, seed):
    return stages_of(record_path(algorithm, SCENE, pixel, seed), SCENE)


class Timeline(unittest.TestCase):
    def test_one_path_plays_in_the_order_it_happened(self):
        for algorithm in ALGORITHMS:
            for seed in range(20):
                path = stages(algorithm, 35, seed)
                groups = line_up([path])
                self.assertEqual([s for g in groups for s in g], path, algorithm.name)
                for group in groups:  # only shadow rays go out together
                    self.assertTrue(len(group) == 1 or group[0].kind == "shadow")

    def test_all_paths_keep_their_own_order(self):
        for algorithm in ALGORITHMS:
            paths = [stages(algorithm, pixel, 0) for pixel in range(SCENE.camera.pixels)]
            groups = line_up(paths)
            for path in paths:
                slots = [s.slot for s in path]
                self.assertEqual(slots, sorted(slots), algorithm.name)
                self.assertEqual(path[-1].slot, len(groups) - 1)
            for group in groups:
                self.assertEqual(len({s.kind for s in group}), 1)

    def test_light_is_only_sent_back_if_the_algorithm_counted_it(self):
        def ends_at_light(name):
            algorithm = ROOT / "core" / "algorithms" / f"{name}.py"
            paths = [record_path(algorithm, SCENE, 35, seed) for seed in range(300)]
            return [p for p in paths if p.ending == "light"]

        self.assertTrue(all(p.counted for p in ends_at_light("path_tracer")))
        for path in ends_at_light("path_tracer_2_nee"):  # skips light found by a diffuse bounce
            last = [s for s in path.steps if hasattr(s, "weight")][-1]
            mirror = np.allclose(last.direction, reflect(last.incoming, last.normal))
            self.assertEqual(path.counted, mirror)

    def test_pixels_make_their_own_random_choices(self):
        algorithm = ROOT / "core" / "algorithms" / "path_tracer.py"
        app = SimpleNamespace(scene=SCENE, algorithm_path=algorithm, subpixel=True)
        paths = record_paths(app, range(SCENE.camera.pixels), 0)
        height = lambda p: SCENE.camera.ray(p.pixel, 0).direction @ p.steps[0].ray.direction
        self.assertGreater(len({round(height(p), 7) for p in paths}), 10)
        again = record_paths(app, [35], 0)[0]
        np.testing.assert_array_equal(again.steps[0].ray.direction, paths[35].steps[0].ray.direction)

    def test_rays_join_up(self):
        for algorithm in ALGORITHMS:
            rays = [s for s in stages(algorithm, 35, 3) if s.kind == "trace"]
            for before, after in zip(rays, rays[1:]):
                np.testing.assert_allclose(before.end, after.start)


if __name__ == "__main__":
    unittest.main()
