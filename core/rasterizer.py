"""Rasterization with a depth buffer: the other classic way to make an image.

A path tracer goes through the pixels and asks each one: which surface do you
see? A rasterizer turns that around. It goes through the triangles and asks each
one: which pixels do you cover?

Several triangles can cover the same pixel, and only the nearest one should be
seen. So the rasterizer remembers, for every pixel, how far away the surface is
that it has drawn there. That memory is the depth buffer. A new surface is only
drawn where it is nearer.

In 3D, a solid object is made of flat triangles, and each covers an area of the
image. Here everything has one dimension less. A solid object is a triangle made
of three flat sides, and each side covers a stretch of the row of pixels.

There are no lights and no bounces here. Each surface simply shows its color.
"""

from math import ceil

import numpy as np

from core.scene import unit_vector

NEAREST = 0.01  # anything closer to the camera than this is cut off


def rasterize(scene):
    """Returns the color and the depth of every pixel."""
    pixels = scene.camera.pixels
    color_buffer = np.zeros((pixels, 3))  # black
    depth_buffer = np.full(pixels, np.inf)  # nothing there, so infinitely far away

    for triangle in scene.objects:
        draw_triangle(scene.camera, triangle, color_buffer, depth_buffer)
    return color_buffer, depth_buffer


def draw_triangle(camera, triangle, color_buffer, depth_buffer):
    """Draw one triangle into the buffers, over whatever is there already."""
    corners = [to_camera_space(camera, vertex) for vertex in triangle.vertices]

    for i in range(3):
        side = clip(corners[i], corners[(i + 1) % 3])
        if side is None:
            continue  # all of it is behind the camera
        start, end = side

        start_x, end_x = project(camera, start), project(camera, end)
        if not faces_camera(start_x, end_x):
            continue  # it is hidden behind the triangle itself

        for pixel in covered_pixels(start_x, end_x, camera.pixels):
            depth = interpolate_depth(pixel, start_x, end_x, start[0], end[0])
            if depth < depth_buffer[pixel]:  # the depth test
                depth_buffer[pixel] = depth
                color_buffer[pixel] = triangle.material.albedo


def to_camera_space(camera, point):
    """A point as the camera sees it: (how far ahead, how far up)."""
    offset = np.asarray(point) - np.array(camera.position)
    depth = np.dot(offset, unit_vector(camera.direction))
    height = np.dot(offset, unit_vector(camera.direction + 90))
    return np.array([depth, height])


def clip(start, end):
    """Cut off the part of a side that is behind the camera. None if all of it is."""
    if start[0] <= NEAREST and end[0] <= NEAREST:
        return None
    if start[0] >= NEAREST and end[0] >= NEAREST:
        return start, end
    cut = start + (end - start) * (NEAREST - start[0]) / (end[0] - start[0])
    return (cut, end) if start[0] < NEAREST else (start, cut)


def project(camera, point):
    """Where a point lands in the image, measured in pixels from the top.

    Dividing by depth is what makes far things look small. This is the exact
    opposite of Camera.ray, which goes from a place in the image to a direction.
    """
    depth, height = point
    half_height = np.tan(np.radians(camera.fov / 2))  # of the image, at depth 1
    return camera.pixels * (1 - height / depth / half_height) / 2


def faces_camera(start_x, end_x):
    """Is this the outside of the triangle, or its far side seen from within?

    Corners are listed counterclockwise. So the sides on the front run down the
    image, and the sides on the back run up.
    """
    return start_x < end_x


def covered_pixels(start_x, end_x, pixels):
    """The pixels whose centers lie between the two ends.

    Pixel 3 reaches from 3 to 4, so its center is at 3.5.
    """
    first = max(ceil(start_x - 0.5), 0)
    last = min(ceil(end_x - 0.5), pixels)
    return range(first, last)


def interpolate_depth(pixel, start_x, end_x, start_depth, end_depth):
    """The depth of the surface that is seen through the center of a pixel.

    Equal steps along the image are not equal steps along a tilted surface, so
    blending the two depths would be wrong. Blending 1 / depth is exact.
    """
    t = (pixel + 0.5 - start_x) / (end_x - start_x)  # 0 at the start, 1 at the end
    return 1 / ((1 - t) / start_depth + t / end_depth)
