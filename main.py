"""Open the renderer: python main.py [scene file] [--algorithm name]"""

import argparse
import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit("2DPT needs Python 3.11 or newer.")

from engine.gui.window import App
from engine.render import algorithm_files
from engine.scene_file import SceneError, load_scene

HERE = Path(__file__).parent
DEFAULT_SCENE = HERE / "scenes" / "03_scattered.toml"
ALGORITHMS = {path.stem: path for path in algorithm_files(HERE / "core" / "algorithms")}

parser = argparse.ArgumentParser(description="Render a 2DPT scene.")
parser.add_argument("scene", nargs="?", default=DEFAULT_SCENE, help="a .toml scene file")
parser.add_argument("--algorithm", choices=ALGORITHMS, default="path_tracer")
args = parser.parse_args()

try:
    load_scene(args.scene)
except SceneError as error:
    sys.exit(str(error))
App(args.scene, ALGORITHMS[args.algorithm]).run()
