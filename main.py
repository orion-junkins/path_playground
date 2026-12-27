"""Open a scene: python main.py [scenes/some_scene.toml]"""

import argparse
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("2DPT needs Python 3.11 or newer.")

from pt2d.app.scene_file import SceneError, load_scene
from pt2d.app.window import App

DEFAULT_SCENE = Path(__file__).parent / "scenes" / "01_single.toml"

parser = argparse.ArgumentParser(description="View a 2DPT scene.")
parser.add_argument("scene", nargs="?", default=DEFAULT_SCENE, help="a .toml scene file")
path = parser.parse_args().scene

try:
    load_scene(path)
except SceneError as error:
    sys.exit(str(error))
App(path).run()
