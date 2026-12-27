"""Convert between colors as shown on a screen and amounts of light.

Screens are not linear: a value of 0.5 gives off far less than half of the light
that 1.0 does. Adding and scaling light only works on real amounts, so scene
colors are converted on the way in, and the image is converted on the way out.
Both use the standard sRGB curve.
"""

import numpy as np


def screen_to_light(color):
    color = np.asarray(color, dtype=float)
    return np.where(color <= 0.04045, color / 12.92, ((color + 0.055) / 1.055) ** 2.4)


def light_to_screen(light):
    """Anything brighter than the screen can show is cut off at 1."""
    light = np.clip(light, 0, 1)
    return np.where(light <= 0.0031308, light * 12.92, 1.055 * light ** (1 / 2.4) - 0.055)
