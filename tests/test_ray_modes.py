"""Check the timeline behind the ray animations. No window is opened.

    python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import numpy as np

from engine.gui.modes._paths import line_up, stages_of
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
                self.assertEqual([g[0] for g in groups], path, algorithm.name)
                self.assertEqual([s.slot for s in path], list(range(len(path))))

    def test_all_paths_keep_their_own_order(self):
        for algorithm in ALGORITHMS:
            paths = [stages(algorithm, pixel, 0) for pixel in range(SCENE.camera.pixels)]
            groups = line_up(paths)
            for path in paths:
                slots = [s.slot for s in path]
                self.assertEqual(slots, sorted(set(slots)), algorithm.name)
                self.assertEqual(path[-1].slot, len(groups) - 1)
            for group in groups:
                self.assertEqual(len({s.kind for s in group}), 1)

    def test_rays_join_up(self):
        for algorithm in ALGORITHMS:
            rays = [s for s in stages(algorithm, 35, 3) if s.kind == "trace"]
            for before, after in zip(rays, rays[1:]):
                np.testing.assert_allclose(before.end, after.start)


if __name__ == "__main__":
    unittest.main()
