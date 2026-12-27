"""Check the noise measurements against NumPy and against known answers."""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.scene import Camera, Scene
from engine.noise import convergence
from engine.render import Render


def noisy(scene, ray, rng):
    """Black nine times out of ten."""
    return np.array([3.0, 2.0, 1.0]) * (rng.random() < 0.1)


class Noise(unittest.TestCase):
    def test_render_keeps_history_and_variance(self):
        render = Render("noisy.py", noisy, Scene("", camera=Camera(pixels=5)))
        for _ in range(500):
            render.add_sample()
        history = np.array([render.history(p) for p in range(5)])
        self.assertEqual(history.shape, (5, 500))
        np.testing.assert_allclose(history.mean(axis=1), render.image.mean(axis=1), atol=1e-6)
        np.testing.assert_allclose(render.variance, history.var(axis=1, ddof=1), rtol=1e-4)

    def test_convergence_matches_numpy_at_every_count(self):
        samples = np.random.default_rng(2).random(3000)
        counts, average, error = convergence(samples)
        self.assertEqual((counts[0], counts[-1]), (1, 3000))
        for n, mean, wrong in list(zip(counts, average, error))[1:]:
            self.assertAlmostEqual(mean, samples[:n].mean())
            self.assertAlmostEqual(wrong, samples[:n].std(ddof=1) / np.sqrt(n))

    def test_equal_samples_have_no_noise_at_all(self):
        self.assertFalse(convergence(np.full(5000, 0.1, dtype=np.float32))[2].any())
        render = Render("same.py", lambda scene, ray, rng: np.full(3, 0.1), Scene(""))
        for _ in range(300):
            render.add_sample()
        self.assertFalse(render.variance.any())

    def test_four_times_the_samples_halve_the_error(self):
        # A coin toss has standard deviation 1/2.
        tosses = np.random.default_rng(3).integers(0, 2, 40000)
        for count in (2500, 10000, 40000):
            self.assertAlmostEqual(convergence(tosses[:count])[2][-1], 0.5 / np.sqrt(count), delta=0.0001)


if __name__ == "__main__":
    unittest.main()
