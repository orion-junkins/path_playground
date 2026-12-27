"""Load an algorithm, and run it in the background.

An algorithm is a Python file with a function `radiance(scene, ray, rng)`. This
keeps calling core/image.py on another thread and averages what comes back, so
the window stays responsive while the image sharpens.
"""

import importlib.util
import threading
import time
import traceback
from pathlib import Path

import numpy as np

from core.image import sample_image
from engine.noise import ROUNDING

MAX_SAMPLES = 20000


class AlgorithmError(Exception):
    """An algorithm file could not be used. The message is meant for the user."""


def algorithm_files(folder):
    return sorted(p for p in Path(folder).glob("*.py") if not p.name.startswith("_"))


def load_algorithm(path, function="radiance", takes="scene, ray, rng"):
    """Read an algorithm file afresh and return its main function."""
    path = Path(path)
    spec = importlib.util.spec_from_file_location(f"algorithm_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    try:
        # Compile here rather than through the import cache, so edits always show.
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), module.__dict__)
    except Exception as error:
        raise AlgorithmError(_describe(error, path)) from error
    if not callable(getattr(module, function, None)):
        raise AlgorithmError(f"{path.name} needs a function {function}({takes})")
    return getattr(module, function)


class Render:
    """An image being built up, one sample per pixel at a time.

    Read `image`, `samples` and `error` at any time. Nothing happens until a
    Renderer is told to work on it, and it can be put aside and resumed.

    To show how noisy the image is, it also keeps track of brightness, which is
    the average of red, green and blue:

        variance     for each pixel, how much single samples differ
        history(p)   the brightness of every sample so far of pixel p
    """

    def __init__(self, algorithm_path, radiance, scene, subpixel=True):
        self.scene = scene
        self.image = np.zeros((scene.camera.pixels, 3))
        self.samples = 0
        self.error = ""
        self._path = Path(algorithm_path)
        self._radiance = radiance
        self._subpixel = subpixel
        self._rng = np.random.default_rng(0)
        self._total = np.zeros_like(self.image)

        pixels = scene.camera.pixels
        self.variance = np.zeros(pixels)
        self._brightness = np.zeros((MAX_SAMPLES, pixels), dtype=np.float32)
        self._sum, self._sum_squares = np.zeros(pixels), np.zeros(pixels)

    @property
    def finished(self):
        return bool(self.error) or self.samples >= MAX_SAMPLES

    def add_sample(self):
        try:
            sample = sample_image(self._radiance, self.scene, self._rng, self._subpixel)
        except Exception as error:  # a mistake in an algorithm should not end the app
            self.error = _describe(error, self._path)
            return
        self._total += sample
        self._count_brightness(sample.mean(axis=1))
        self.samples += 1
        self.image = self._total / self.samples

    def history(self, pixel):
        return self._brightness[: self.samples, pixel]

    def _count_brightness(self, brightness):
        """Update the variance without going through all earlier samples again."""
        self._brightness[self.samples] = brightness
        self._sum += brightness
        self._sum_squares += brightness**2
        count = self.samples + 1
        if count > 1:
            spread = self._sum_squares - self._sum**2 / count
            # When all samples are equal, rounding leaves a tiny spread behind.
            self.variance = np.where(spread < ROUNDING * self._sum_squares, 0, spread) / (count - 1)


class Renderer:
    """A background thread that keeps adding samples to the current Render."""

    def __init__(self):
        self.current = None  # set this to a Render, or None to rest
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            render = self.current
            if render is None or render.finished:
                time.sleep(0.01)
            else:
                render.add_sample()


def _describe(error, path):
    """Name the mistake, and the line of the algorithm file that led to it."""
    line = getattr(error, "lineno", None)
    for frame in traceback.extract_tb(error.__traceback__):
        if Path(frame.filename) == Path(path):
            line = frame.lineno
    where = f"{Path(path).name}, line {line}" if line else Path(path).name
    return f"{where}: {type(error).__name__}: {error}"
