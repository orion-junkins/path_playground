"""Check the rasterizer against ray tracing, which finds the same surfaces another way.

    python -m unittest discover tests
"""

import sys
import unittest
from dataclasses import replace
from itertools import permutations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from core.rasterizer import NEAREST, clip, covered_pixels, interpolate_depth, project, rasterize, to_camera_space
from core.scene import Camera, Scene, Triangle, unit_vector
from engine.record_raster import record_raster
from engine.scene_file import load_frames, load_scene


def trace(scene):
    """The same image, made by sending a ray through the center of every pixel."""
    camera = scene.camera
    color, depth = np.zeros((camera.pixels, 3)), np.full(camera.pixels, np.inf)
    for pixel in range(camera.pixels):
        ray = camera.ray(pixel, 0.5)
        hit = scene.intersect(ray, include_lights=False)
        if hit:
            color[pixel] = hit.material.albedo
            depth[pixel] = hit.distance * np.dot(ray.direction, unit_vector(camera.direction))
    return color, depth


class Rasterizer(unittest.TestCase):
    def assertSameImage(self, a, b):
        for one, other in zip(a, b):
            np.testing.assert_allclose(one, other, atol=1e-9)

    def test_every_scene_matches_ray_tracing(self):
        for path in sorted((ROOT / "scenes").glob("*.toml")):
            for scene in load_frames(path)[0][::10]:
                with self.subTest(scene=path.name):
                    self.assertSameImage(rasterize(scene), trace(scene))

    def test_a_turned_camera_matches_ray_tracing(self):
        scene = load_scene(ROOT / "scenes" / "04_crowded.toml")
        for direction in range(0, 360, 30):
            camera = Camera(position=(0.5, 0.02), direction=direction, fov=80, pixels=101)
            turned = replace(scene, camera=camera)
            with self.subTest(direction=direction):
                self.assertSameImage(rasterize(turned), trace(turned))

    def test_a_triangle_that_reaches_behind_the_camera(self):
        triangle = Triangle(np.array([[0.9, 0.1], [0.9, 0.45], [-0.5, 0.2]]))
        scene = Scene("", objects=[triangle])
        self.assertTrue(np.isfinite(rasterize(scene)[1]).any())
        self.assertSameImage(rasterize(scene), trace(scene))

    def test_the_drawing_order_does_not_matter(self):
        for name in ("08_overlap.toml", "09_crossing.toml"):
            scene = load_scene(ROOT / "scenes" / name)
            for objects in permutations(scene.objects):
                self.assertSameImage(rasterize(replace(scene, objects=list(objects))), rasterize(scene))


class Steps(unittest.TestCase):
    def test_project_undoes_camera_ray(self):
        camera = Camera(direction=25, pixels=20)
        ray = camera.ray(7, 0.25)
        point = to_camera_space(camera, ray.origin + 0.6 * ray.direction)
        self.assertAlmostEqual(project(camera, point), 7.25)

    def test_neighbors_share_no_pixel_and_leave_no_gap(self):
        left, right = covered_pixels(1.2, 4.5, 8), covered_pixels(4.5, 6.9, 8)
        self.assertEqual([*left, *right], [1, 2, 3, 4, 5, 6])
        self.assertEqual(list(covered_pixels(-3, 50, 4)), [0, 1, 2, 3])
        self.assertEqual(list(covered_pixels(2.6, 3.4, 8)), [])

    def test_depth_is_exact_at_the_ends_and_not_halfway_in_between(self):
        self.assertAlmostEqual(interpolate_depth(0, 0.5, 4.5, 1, 3), 1)
        self.assertAlmostEqual(interpolate_depth(4, 0.5, 4.5, 1, 3), 3)
        self.assertAlmostEqual(interpolate_depth(2, 0.5, 4.5, 1, 3), 1.5)

    def test_clip(self):
        ahead, behind = np.array([1.0, 1.0]), np.array([-1.0, 0.0])
        self.assertIsNone(clip(behind, behind))
        self.assertAlmostEqual(clip(behind, ahead)[0][0], NEAREST)
        self.assertAlmostEqual(clip(ahead, behind)[1][0], NEAREST)


class Record(unittest.TestCase):
    def setUp(self):
        self.scene = load_scene(ROOT / "scenes" / "08_overlap.toml")

    def test_the_record_ends_with_the_real_image(self):
        for path in sorted((ROOT / "scenes").glob("*.toml")):
            scene = load_scene(path)
            draws = record_raster(scene)
            self.assertEqual(len(draws), len(scene.objects))
            color, depth = rasterize(scene)
            np.testing.assert_array_equal(draws[-1].color_after, color)
            np.testing.assert_array_equal(draws[-1].depth_after, depth)

    def test_fragments_explain_what_changed(self):
        draws = record_raster(self.scene)
        for draw in draws:
            for fragment in draw.fragments:
                self.assertEqual(fragment.written, fragment.depth < draw.depth_before[fragment.pixel])
            changed = np.flatnonzero(draw.depth_before != draw.depth_after)
            self.assertEqual([f.pixel for f in sorted(draw.fragments, key=lambda f: f.pixel) if f.written],
                             list(changed))

    def test_the_overlap_scene_shows_every_outcome(self):
        first, far, near = record_raster(self.scene)
        self.assertTrue(all(f.written for f in first.fragments))
        self.assertEqual({f.written for f in far.fragments}, {True, False})
        self.assertTrue(all(f.written for f in near.fragments))
        self.assertTrue(any(np.isfinite(near.depth_before[f.pixel]) for f in near.fragments))

    def test_far_to_near_needs_no_depth_test_unless_triangles_cross(self):
        right = rasterize(self.scene)[0]
        painted = record_raster(self.scene, "far", depth_test=False)[-1].color_after
        np.testing.assert_array_equal(painted, right)
        wrong = record_raster(self.scene, "near", depth_test=False)[-1].color_after
        self.assertFalse(np.array_equal(wrong, right))

        crossing = load_scene(ROOT / "scenes" / "09_crossing.toml")
        right = rasterize(crossing)[0]
        for order in ("far", "near", "file"):
            painted = record_raster(crossing, order, depth_test=False)[-1].color_after
            self.assertFalse(np.array_equal(painted, right))


if __name__ == "__main__":
    unittest.main()
