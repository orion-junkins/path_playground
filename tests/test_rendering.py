"""Check the renderers against answers worked out another way.

    python -m unittest discover tests
"""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.brdf import sample_cosine
from core.rays import Ray
from core.scene import AreaLight, Material, Scene, Triangle
from engine.render import load_algorithm

path_tracer = load_algorithm(ROOT / "core" / "algorithms" / "path_tracer.py")
ambient_occlusion = load_algorithm(ROOT / "core" / "algorithms" / "ambient_occlusion.py")

DOWN = np.array([0.0, -1.0])


def average(radiance, scene, ray, count=20000):
    rng = np.random.default_rng(1)
    samples = np.array([radiance(scene, ray, rng) for _ in range(count)])
    return samples.mean(axis=0), 4 * samples.std(axis=0) / np.sqrt(count) + 1e-9


def floor(material):
    """A wide triangle whose flat top lies at y = 0.2."""
    return Triangle(np.array([[0.5, -3.0], [4.0, 0.2], [-3.0, 0.2]]), material)


def light_above(width=0.4, height=0.8):
    return AreaLight(position=(0.5, height), direction=-90, width=width)


class Rendering(unittest.TestCase):
    def test_diffuse_floor_matches_exact_answer(self):
        # The light covers angles -a to a, so the integral of cos is 2 sin(a),
        # and the answer is (albedo / 2) * emission * 2 sin(a).
        material = Material(color=(0.9, 0.5, 0.2))
        scene = Scene("", objects=[floor(material)], lights=[light_above()])
        sin_a = 0.2 / np.hypot(0.2, 0.6)
        exact = material.albedo * scene.lights[0].emission * sin_a
        mean, error = average(path_tracer, scene, Ray(np.array([0.5, 0.5]), DOWN))
        self.assertTrue(np.all(abs(mean - exact) < error), (mean, exact))

    def test_mirror_shows_the_tinted_light(self):
        material = Material(color=(0.9, 0.5, 0.2), specularity=1.0)
        scene = Scene("", objects=[floor(material)], lights=[light_above()])
        mean, error = average(path_tracer, scene, Ray(np.array([0.5, 0.5]), DOWN))
        exact = material.albedo * scene.lights[0].emission
        self.assertTrue(np.all(abs(mean - exact) < error), (mean, exact))

    def test_light_is_dark_from_behind(self):
        scene = Scene("", lights=[light_above()])
        seen = path_tracer(scene, Ray(np.array([0.5, 0.95]), DOWN), np.random.default_rng(0))
        self.assertEqual(seen.max(), 0)

    def test_russian_roulette_does_not_change_the_average(self):
        # Two facing walls give many bounces. Compare with a fixed, long cutoff.
        material = Material(color=(0.9, 0.8, 0.7))
        ceiling = Triangle(np.array([[0.7, 0.5], [3.0, 0.5], [1.5, 3.0]]), material)
        scene = Scene("", objects=[floor(material), ceiling], lights=[light_above()])

        def long_paths(scene, ray, rng):
            throughput = np.ones(3)
            for _ in range(60):
                hit = scene.intersect(ray)
                if hit is None:
                    return np.zeros(3)
                if hit.material is None:
                    return throughput * hit.emission
                throughput = throughput * hit.material.albedo
                ray = Ray(hit.point, sample_cosine(hit.normal, rng))
            return np.zeros(3)

        ray = Ray(np.array([0.8, 0.4]), DOWN)
        a, a_error = average(path_tracer, scene, ray)
        b, b_error = average(long_paths, scene, ray)
        self.assertTrue(np.all(abs(a - b) < np.hypot(a_error, b_error)), (a, b))

    def test_ambient_occlusion_matches_exact_answer(self):
        # A block of width 0.2 right above the point covers angles -a to a.
        # The blocked share of the cosine is sin(a).
        block = Triangle(np.array([[0.4, 0.4], [0.6, 0.4], [0.5, 0.6]]), Material())
        scene = Scene("", objects=[floor(Material()), block], lights=[light_above()])
        exact = 1 - 0.1 / np.hypot(0.1, 0.2)
        mean, error = average(ambient_occlusion, scene, Ray(np.array([0.5, 0.3]), DOWN))
        self.assertTrue(np.all(abs(mean - exact) < error), (mean, exact))

    def test_camera_covers_its_field_of_view_from_the_top(self):
        camera = Scene("").camera
        top, bottom = camera.ray(0, 0), camera.ray(camera.pixels - 1, 1)
        angles = [np.degrees(np.arctan2(r.direction[1], r.direction[0])) for r in (top, bottom)]
        np.testing.assert_allclose(angles, [camera.fov / 2, -camera.fov / 2])


if __name__ == "__main__":
    unittest.main()
