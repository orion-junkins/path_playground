"""Turn an algorithm into an image.

An algorithm gives one random sample of the light arriving along a ray. A pixel
is the average of many samples, so the engine calls this again and again and
averages the results. The noise fades as the samples add up: four times as many
samples halve it.
"""

import numpy as np


def sample_image(radiance, scene, rng):
    """One random sample for every pixel. In 2D, the image is a single row."""
    camera = scene.camera
    image = np.zeros((camera.pixels, 3))
    for pixel in range(camera.pixels):
        ray = camera.ray(pixel, offset=rng.random())  # a random spot in the pixel
        image[pixel] = radiance(scene, ray, rng)
    return image
