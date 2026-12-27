"""Check scene files, and scenes that move.

    python -m unittest discover tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

from engine.gui.playback import Playback
from engine.scene_file import SceneError, load_frames, load_scene


def frames(text):
    with tempfile.TemporaryDirectory(dir=ROOT) as folder:
        path = Path(folder) / "scene.toml"
        path.write_text(text, encoding="utf-8")
        return load_frames(path)


class SceneFiles(unittest.TestCase):
    def test_every_scene_loads(self):
        for path in (ROOT / "scenes").glob("*.toml"):
            self.assertTrue(load_scene(path).objects, path.name)

    def test_a_still_scene_has_one_frame(self):
        self.assertEqual(len(frames("[[objects]]")[0]), 1)

    def test_motion_goes_from_start_to_end(self):
        scenes, duration = frames(
            "duration = 2\n[[objects]]\nposition = [0.2, 0.4]\n"
            "end = { position = [0.6, 0.8], specularity = 1.0 }"
        )
        self.assertEqual(duration, 2)
        middles = [s.objects[0].vertices.mean(axis=0) for s in scenes]
        np.testing.assert_allclose(middles[0], [0.2, 0.4])
        np.testing.assert_allclose(middles[len(scenes) // 2], [0.4, 0.6])
        np.testing.assert_allclose(middles[-1], [0.6, 0.8])
        self.assertEqual([scenes[i].objects[0].material.specularity for i in (0, 15, 30)], [0, 0.5, 1])

    def test_mistakes_in_motion_are_explained(self):
        for text, words in (
            ("end = { colour = [1, 1, 1] }", "colour"),
            ("end = { size = 'big' }", "must be a number"),
            ("end = { position = [1, 2, 3] }", "list of 2"),
            ("end = 4", "table"),
            ("end = { vertices = [[0, 0], [1, 0], [0, 1]] }", "vertices"),
            ("position = 3\nend = { position = [1, 1] }", "list of 2"),
            ("vertices = [[0, 0], [1, 0], [0, 1]]\nend = { rotation = 9 }", "not both"),
        ):
            with self.assertRaisesRegex(SceneError, words, msg=text):
                frames("[[objects]]\n" + text)
        with self.assertRaisesRegex(SceneError, "duration"):
            frames("duration = 0\n[[objects]]")

    def test_playback_runs_there_and_back(self):
        playback = Playback(11, 4)
        seen = []
        for position in (0, 0.5, 1, 1.5, 1.99):
            playback._position = position
            seen.append(playback.frame)
        self.assertEqual(seen, [0, 5, 10, 5, 0])
        playback.go_to(7)
        self.assertEqual((playback.frame, playback.playing), (7, False))


if __name__ == "__main__":
    unittest.main()
