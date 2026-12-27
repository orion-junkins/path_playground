"""Load an algorithm, and run it in the background.

An algorithm is a Python file with a function `radiance(scene, ray, rng)`. This
keeps calling core/image.py on another thread and averages what comes back, so
the window stays responsive while the image sharpens.
"""

import importlib.util
import threading
import traceback
from pathlib import Path

import numpy as np

from core.image import sample_image

MAX_SAMPLES = 20000


class AlgorithmError(Exception):
    """An algorithm file could not be used. The message is meant for the user."""


def algorithm_files(folder):
    return sorted(p for p in Path(folder).glob("*.py") if not p.name.startswith("_"))


def load_algorithm(path):
    """Read an algorithm file afresh and return its radiance function."""
    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"algorithm_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    try:
        # Compile here rather than through the import cache, so edits always show.
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    except Exception as error:
        raise AlgorithmError(_describe(error, path)) from error
    if not callable(getattr(module, "radiance", None)):
        raise AlgorithmError(f"{path.name} needs a function radiance(scene, ray, rng)")
    return module.radiance


class Render:
    """A render in progress. Read `image`, `samples` and `error` at any time."""

    def __init__(self, algorithm_path, radiance, scene):
        self.image = np.zeros((scene.camera.pixels, 3))
        self.samples = 0
        self.error = ""
        self._path = Path(algorithm_path)
        self._stopped = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(radiance, scene), daemon=True)
        self._thread.start()

    def stop(self):
        self._stopped.set()

    def _run(self, radiance, scene):
        rng = np.random.default_rng(0)
        total = np.zeros_like(self.image)
        try:
            for samples in range(1, MAX_SAMPLES + 1):
                total += sample_image(radiance, scene, rng)
                self.image, self.samples = total / samples, samples
                if self._stopped.is_set():
                    return
        except Exception as error:  # a mistake in an algorithm should not end the app
            self.error = _describe(error, self._path)


def _describe(error, path):
    """Name the mistake, and the line of the algorithm file that led to it."""
    line = getattr(error, "lineno", None)
    for frame in traceback.extract_tb(error.__traceback__):
        if Path(frame.filename) == Path(path):
            line = frame.lineno
    where = f"{Path(path).name}, line {line}" if line else Path(path).name
    return f"{where}: {type(error).__name__}: {error}"
