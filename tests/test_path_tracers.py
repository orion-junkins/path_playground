"""Check that every path tracer gives the same image, only with different noise.

    python -m unittest discover tests
"""

import unittest

import numpy as np

from test_rendering import DOWN, ROOT, floor, light_above

from core.rays import Ray
from core.scene import AreaLight, Material, Scene, Triangle
from engine.render import algorithm_files, load_algorithm
from engine.scene_file import load_scene

TRACERS = {
    path.stem: load_algorithm(path)
    for path in algorithm_files(ROOT / "core" / "algorithms")
    if path.stem.startswith("path_tracer")
}
SAMPLES = 3000


def sample(radiance, scene, ray, count=SAMPLES):
    rng = np.random.default_rng(1)
    return np.array([radiance(scene, ray, rng) for _ in range(count)])


def margin(samples):
    return 4.5 * samples.std(axis=0) / np.sqrt(len(samples)) + 1e-9


class PathTracers(unittest.TestCase):
    def check_exact(self, scene, ray, exact):
        for name, radiance in TRACERS.items():
            with self.subTest(name):
                samples = sample(radiance, scene, ray)
                off = abs(samples.mean(axis=0) - exact)
                self.assertTrue(np.all(off < margin(samples)), (samples.mean(axis=0), exact))

    def check_agreement(self, scene, ray):
        reference = sample(TRACERS["path_tracer"], scene, ray, 4 * SAMPLES)
        for name, radiance in TRACERS.items():
            with self.subTest(name):
                samples = sample(radiance, scene, ray)
                off = abs(samples.mean(axis=0) - reference.mean(axis=0))
                allowed = np.hypot(margin(samples), margin(reference))
                self.assertTrue(
                    np.all(off < allowed), (samples.mean(axis=0), reference.mean(axis=0))
                )

    def test_every_kind_is_covered(self):
        self.assertGreaterEqual(len(TRACERS), 7)

    def test_diffuse_floor(self):
        material = Material(color=(0.9, 0.5, 0.2))
        scene = Scene("", objects=[floor(material)], lights=[light_above()])
        exact = material.albedo * scene.lights[0].emission * 0.2 / np.hypot(0.2, 0.6)
        self.check_exact(scene, Ray(np.array([0.5, 0.5]), DOWN), exact)

    def test_half_shadowed_floor(self):
        # A block hides exactly the left half of the light.
        material = Material(color=(0.9, 0.5, 0.2))
        block = Triangle(np.array([[-2.0, 0.6], [0.5, 0.6], [-2.0, 0.7]]), Material(color=(0, 0, 0)))
        scene = Scene("", objects=[floor(material), block], lights=[light_above()])
        exact = material.albedo * scene.lights[0].emission * 0.1 / np.hypot(0.2, 0.6)
        self.check_exact(scene, Ray(np.array([0.5, 0.3]), DOWN), exact)

    def test_blend_of_mirror_and_diffuse(self):
        material = Material(color=(0.9, 0.5, 0.2), specularity=0.4)
        scene = Scene("", objects=[floor(material)], lights=[light_above()])
        diffuse = 0.2 / np.hypot(0.2, 0.6)
        exact = material.albedo * scene.lights[0].emission * (0.4 + 0.6 * diffuse)
        self.check_exact(scene, Ray(np.array([0.5, 0.5]), DOWN), exact)

    def test_light_seen_directly_is_exact(self):
        scene = Scene("", lights=[light_above()])
        self.check_exact(scene, Ray(np.array([0.5, 0.5]), -DOWN), scene.lights[0].emission)

    def test_several_lights_and_bounces(self):
        # Different widths and brightness, one crossing below the floor's horizon
        # and one facing away, with a shiny ceiling to bounce between.
        ceiling = Triangle(np.array([[0.7, 0.5], [3.0, 0.5], [1.5, 3.0]]), Material(specularity=0.3))
        lights = [
            light_above(),
            AreaLight(position=(0.1, 0.25), direction=0, width=0.3, color=(1, 0.2, 0.1), intensity=2),
            AreaLight(position=(0.9, 0.3), direction=0, width=0.1, intensity=20),
        ]
        scene = Scene("", objects=[floor(Material()), ceiling], lights=lights)
        self.check_agreement(scene, Ray(np.array([0.75, 0.4]), DOWN))

    def test_sample_scenes(self):
        for path in sorted((ROOT / "scenes").glob("*.toml")):
            scene = load_scene(path)
            hits = [p for p in range(scene.camera.pixels) if scene.intersect(scene.camera.ray(p, 0.5))]
            for pixel in hits[:: max(1, len(hits) // 2)][:2]:
                with self.subTest(f"{path.name}, pixel {pixel}"):
                    self.check_agreement(scene, scene.camera.ray(pixel, 0.5))

    def test_a_scene_without_lights_is_black(self):
        scene = Scene("", objects=[floor(Material())], lights=[])
        self.check_exact(scene, Ray(np.array([0.5, 0.5]), DOWN), np.zeros(3))

    def test_aiming_is_less_noisy_than_luck(self):
        scene = Scene("", objects=[floor(Material())], lights=[light_above()])
        ray = Ray(np.array([0.5, 0.5]), DOWN)
        noise = {name: sample(r, scene, ray, 3000).std(axis=0).max() for name, r in TRACERS.items()}
        basic, nee = noise["path_tracer"], noise["path_tracer_2_nee"]
        self.assertLess(basic, noise["path_tracer_1_uniform"])
        self.assertLess(nee, basic / 5)
        for name in ("path_tracer_4_stratified", "path_tracer_5_resampled"):
            self.assertLess(noise[name], nee)
        # Nothing casts a shadow here, so the exact answer needs no correction.
        self.assertLess(noise["path_tracer_6_control_variate"], 1e-12)


class LightSampling(unittest.TestCase):
    def test_coverage_matches_adding_up_the_cosine(self):
        point, normal = np.array([0.4, 0.2]), np.array([0.6, 0.8])
        for light in (
            light_above(),
            AreaLight(position=(0.7, 0.0), direction=150, width=0.8),  # partly below the surface
            AreaLight(position=(0.2, 0.3), direction=-60, width=0.6),
            AreaLight(position=(0.7, 0.6), direction=0, width=0.2),  # faces away
        ):
            scene = Scene("", lights=[light])
            spots = [scene.sample_light(point, (i + 0.5) / 20000) for i in range(20000)]
            total = np.mean([max(0, s.direction @ normal) / s.pdf for s in spots])
            self.assertAlmostEqual(light.cosine_coverage(point, normal), total, places=4)


if __name__ == "__main__":
    unittest.main()
