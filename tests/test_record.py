"""Check that recording a path matches what the algorithm really does.

    python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.image import sample_image
from engine.record import Sampled, Traced, record_path
from engine.render import algorithm_files, load_algorithm
from engine.scene_file import load_scene

SCENE = load_scene(ROOT / "scenes" / "04_crowded.toml")
ALGORITHMS = algorithm_files(ROOT / "core" / "algorithms")


class Recording(unittest.TestCase):
    def test_every_algorithm_gives_the_same_answer_when_recorded(self):
        for algorithm in ALGORITHMS:
            radiance = load_algorithm(algorithm)
            for seed in range(40):
                rng = np.random.default_rng(seed)
                ray = SCENE.camera.ray(35, rng.random())
                expected = radiance(SCENE, ray, rng)
                path = record_path(algorithm, SCENE, 35, seed)
                np.testing.assert_array_equal(path.radiance, expected, algorithm.name)
                self.assertEqual(path.steps[0].kind, "camera")

    def test_path_tracer_steps_join_up(self):
        for seed in range(40):
            path = record_path(ROOT / "core" / "algorithms" / "path_tracer.py", SCENE, 35, seed)
            for before, after in zip(path.steps, path.steps[1:]):
                if isinstance(after, Sampled):
                    np.testing.assert_allclose(after.point, before.hit.point)
                    np.testing.assert_allclose(after.incoming, before.ray.direction)
                else:
                    self.assertEqual(after.kind, "bounce")
                    np.testing.assert_allclose(after.ray.origin, before.point)
                    np.testing.assert_allclose(after.ray.direction, before.direction)
            if path.ending == "light":
                last = path.steps[-1]
                np.testing.assert_allclose(path.radiance, last.throughput * last.hit.emission)
            else:
                self.assertEqual(path.radiance.max(), 0)

    def test_pixel_centers_are_the_same_every_time(self):
        def straight_up(scene, ray, rng):
            return np.full(3, ray.direction[1])

        rng = np.random.default_rng(0)
        images = [sample_image(straight_up, SCENE, rng, subpixel=False) for _ in range(2)]
        np.testing.assert_array_equal(*images)
        spread = [sample_image(straight_up, SCENE, rng) for _ in range(2)]
        self.assertTrue(np.all(spread[0] != spread[1]))


if __name__ == "__main__":
    unittest.main()
