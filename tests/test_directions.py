"""Check the measurements behind the BRDF views."""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.brdf import sample_brdf
from core.scene import AreaLight, Camera, Material, Scene, Triangle
from engine.directions import BounceCounter, brdf_samplers, direct_light, first_hit, from_angle, to_angle


class Directions(unittest.TestCase):
    def test_angles_go_there_and_back(self):
        normal = np.array([0.6, -0.8])
        for angle in (-80, -10, 0, 35, 89):
            self.assertAlmostEqual(to_angle(from_angle(angle, normal), normal), angle)

    def test_bounces_are_split_between_the_lobe_and_the_mirror(self):
        self.assertIn("sample_brdf", brdf_samplers())
        material = Material(color=(0.8, 0.8, 0.8), specularity=0.3)
        counter = BounceCounter(sample_brdf, material, arriving_from=-40)
        counter.add(20000)
        self.assertAlmostEqual(to_angle(counter.mirror, np.array([0.0, 1.0])), 40)
        self.assertAlmostEqual(counter.mirror_rays / counter.total, 0.3, delta=0.02)
        self.assertAlmostEqual(counter.reflected, material.albedo[0])
        rays, _ = counter.densities()
        middle = np.radians((np.arange(counter.BINS) + 0.5) * 180 / counter.BINS - 90)
        np.testing.assert_allclose(rays, 0.7 * np.cos(middle) / 2, atol=0.04)

    def _above(self, material):
        """A camera and a light above a floor, both looking straight down at it."""
        floor = Triangle(np.array([[0.5, -3.0], [4.0, 0.2], [-3.0, 0.2]]), material)
        light = AreaLight(position=(0.5, 0.8), direction=-90, width=0.4)
        camera = Camera(position=(0.5, 0.5), direction=-90, fov=10, pixels=1)
        return Scene("", camera=camera, objects=[floor], lights=[light])

    def test_direct_light_adds_up_to_the_exact_answer(self):
        material = Material(color=(0.9, 0.5, 0.2), specularity=0.25)
        scene = self._above(material)
        ray, hit = first_hit(scene, 0)
        angles, arriving, share, mirror = direct_light(scene, ray, hit, count=3600)
        emission = scene.lights[0].emission.mean()
        diffuse = (arriving * share).sum() * np.radians(angles[1] - angles[0])
        exact = 0.75 * material.albedo.mean() * emission * 0.2 / np.hypot(0.2, 0.6)
        self.assertAlmostEqual(diffuse, exact, delta=0.005 * exact)
        np.testing.assert_allclose(mirror, (0, emission, 0.25 * material.albedo.mean()), atol=1e-9)


if __name__ == "__main__":
    unittest.main()
