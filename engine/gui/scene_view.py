"""Draw a Scene into a square drawing area."""

import dearpygui.dearpygui as dpg
import numpy as np

from core.scene import unit_vector
from engine.gui import style


def to_screen(side):
    """A function from scene positions to positions in a square drawing."""
    return lambda point: [float(point[0]) * side, (1 - float(point[1])) * side]


def draw_scene(parent, scene, side):
    """Draw the unit square at `side` screen pixels, with y pointing up."""
    screen = to_screen(side)
    dpg.draw_rectangle(
        [0, 0], [side, side], fill=style.SCENE, color=style.SCENE, parent=parent
    )
    _draw_grid(parent, screen)
    _draw_view_cone(parent, screen, scene.camera)
    for light in scene.lights:
        _draw_light(parent, screen, light)
    for triangle in scene.objects:
        _draw_triangle(parent, screen, triangle)
    _draw_camera(parent, screen, scene.camera)
    dpg.draw_rectangle([0, 0], [side, side], color=style.LINE, parent=parent)


def _draw_grid(parent, screen):
    for tick in (0.2, 0.4, 0.6, 0.8):
        dpg.draw_line(screen((tick, 0)), screen((tick, 1)), color=style.GRID, parent=parent)
        dpg.draw_line(screen((0, tick)), screen((1, tick)), color=style.GRID, parent=parent)
        x, y = screen((tick, 0))
        dpg.draw_text([x + 5, y - 19], f"{tick}", color=style.MUTED, size=13, parent=parent)
        x, y = screen((0, tick))
        dpg.draw_text([x + 6, y - 17], f"{tick}", color=style.MUTED, size=13, parent=parent)


def _draw_view_cone(parent, screen, camera):
    eye = np.array(camera.position)
    # Reach far enough to leave the square; the drawing area clips the rest.
    # Very wide views are split in two so that stays true.
    slices = 1 if camera.fov <= 90 else 2
    angles = np.linspace(-camera.fov / 2, camera.fov / 2, slices + 1) + camera.direction
    rim = [screen(eye + 3 * unit_vector(a)) for a in angles]
    for a, b in zip(rim, rim[1:]):
        dpg.draw_triangle(
            screen(eye), a, b, fill=(*style.ACCENT, 13), color=(0, 0, 0, 0), parent=parent
        )
    for edge in (rim[0], rim[-1]):
        dpg.draw_line(screen(eye), edge, color=(*style.ACCENT, 90), parent=parent)


def _draw_camera(parent, screen, camera):
    eye = np.array(camera.position)
    forward = unit_vector(camera.direction)
    side = unit_vector(camera.direction + 90)
    body = [
        eye + forward * f + side * s
        for f, s in ((-0.038, 0.017), (-0.006, 0.017), (-0.006, -0.017), (-0.038, -0.017))
    ]
    lens = [eye - forward * 0.006, eye + forward * 0.012 + side * 0.014,
            eye + forward * 0.012 - side * 0.014]
    paint = dict(fill=style.ACCENT, color=style.ACCENT, parent=parent)
    dpg.draw_quad(*[screen(p) for p in body], **paint)
    dpg.draw_triangle(*[screen(p) for p in lens], **paint)


def _draw_light(parent, screen, light):
    a, b = light.endpoints
    facing = unit_vector(light.direction)
    along = (b - a) / light.width
    glow = min(1.0, light.intensity)
    # A soft glow on the side the light faces, built from fading layers.
    layers = 14
    for i in range(1, layers + 1):
        reach = 0.09 * i / layers
        corners = [a, b, b + (facing + 0.5 * along) * reach, a + (facing - 0.5 * along) * reach]
        dpg.draw_quad(
            *[screen(c) for c in corners],
            fill=style.rgb(light.color, 0.022 * glow),
            color=(0, 0, 0, 0),
            parent=parent,
        )
    dpg.draw_line(screen(a), screen(b), color=style.rgb(light.color), thickness=6, parent=parent)


def _draw_triangle(parent, screen, triangle):
    color = triangle.material.color
    # Shinier surfaces get a brighter rim.
    rim = style.mix(style.mix(color, (0, 0, 0), 0.35), (1, 1, 1), triangle.material.specularity)
    dpg.draw_triangle(
        *[screen(v) for v in triangle.vertices],
        fill=style.rgb(color),
        color=style.rgb(rim),
        thickness=3,
        parent=parent,
    )
