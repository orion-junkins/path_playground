"""Turn an algorithm into an image.

An algorithm gives one random sample of the light arriving along a ray. A pixel
is the average of many samples, so the engine calls this again and again and
averages the results. The noise fades as the samples add up: four times as many
samples halve it.
"""

import numpy as np


def sample_image(radiance, scene, rng, subpixel=True):
    """One random sample for every pixel. In 2D, the image is a single row.

    With `subpixel`, each ray goes through a random spot in its pixel, which
    averages everything the pixel covers and softens edges. Without it, every
    ray goes through the exact center.
    """
    camera = scene.camera
    image = np.zeros((camera.pixels, 3))
    for pixel in range(camera.pixels):
        ray = camera.ray(pixel, offset=rng.random() if subpixel else 0.5)
        image[pixel] = radiance(scene, ray, rng)
    return image
