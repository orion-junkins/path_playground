"""Draw the panel next to the scene.

Each section takes the y position it starts at and returns where it ended.
The visualization slots are placeholders for now.
"""

import dearpygui.dearpygui as dpg

from engine.color import light_to_screen
from engine.gui import style

STRIP_HEIGHT = 64
ROW_HEIGHT = 28


def draw_panel(parent, scene, width, height):
    """Draw every section. The image starts black; show_image fills it in."""
    y = _draw_image(parent, scene.camera, 0, width)
    y = _draw_materials(parent, scene.objects, y + 28, width)
    _draw_slots(parent, y + 24, width, height)


def show_image(image, note):
    for i, color in enumerate(light_to_screen(image)):
        dpg.configure_item(f"pixel_{i}", fill=style.rgb(color))
    dpg.configure_item("image_note", text=note)


def _heading(parent, text, note, y, width):
    dpg.draw_text([0, y], text, color=style.TEXT, size=16, parent=parent)
    dpg.draw_text([0, y + 21], note, color=style.MUTED, size=13, parent=parent)
    return y + 46


def _draw_image(parent, camera, y, width):
    y = _heading(parent, "Rendered image", "", y, width)
    dpg.draw_text([0, y - 25], "", color=style.MUTED, size=13, tag="image_note", parent=parent)
    cell = width / camera.pixels
    for i in range(camera.pixels):
        dpg.draw_rectangle(
            [i * cell, y], [(i + 1) * cell, y + STRIP_HEIGHT],
            fill=(0, 0, 0), color=(0, 0, 0, 0), tag=f"pixel_{i}", parent=parent,
        )
    dpg.draw_rectangle([0, y], [width, y + STRIP_HEIGHT], color=style.LINE, parent=parent)
    y += STRIP_HEIGHT + 6
    dpg.draw_text([0, y], "top of view", color=style.MUTED, size=13, parent=parent)
    label = "bottom of view"
    dpg.draw_text([width - 69, y], label, color=style.MUTED, size=13, parent=parent)
    return y + 16


def _draw_materials(parent, objects, y, width):
    y = _heading(parent, "Materials", "Color and specularity of each object", y, width)
    columns = 2
    column_width = width / columns
    shown = objects[:12]
    for i, triangle in enumerate(shown):
        x = (i % columns) * column_width
        top = y + (i // columns) * ROW_HEIGHT
        material = triangle.material
        dpg.draw_rectangle(
            [x, top], [x + 18, top + 18], fill=style.rgb(material.color),
            color=(0, 0, 0, 0), rounding=4, parent=parent,
        )
        bar = [x + 30, x + column_width - 62]
        dpg.draw_rectangle(
            [bar[0], top + 6], [bar[1], top + 12], fill=style.LINE,
            color=(0, 0, 0, 0), rounding=3, parent=parent,
        )
        if material.specularity > 0:
            end = bar[0] + max(6, (bar[1] - bar[0]) * material.specularity)
            dpg.draw_rectangle(
                [bar[0], top + 6], [end, top + 12], fill=style.TEXT,
                color=(0, 0, 0, 0), rounding=3, parent=parent,
            )
        dpg.draw_text(
            [bar[1] + 10, top + 1], f"{material.specularity:.2f}",
            color=style.MUTED, size=14, parent=parent,
        )
    y += -(-len(shown) // columns) * ROW_HEIGHT
    if len(objects) > len(shown):
        more = f"and {len(objects) - len(shown)} more"
        dpg.draw_text([0, y], more, color=style.MUTED, size=13, parent=parent)
        y += 18
    return y


def _draw_slots(parent, y, width, height):
    """Two empty cards that share whatever height is left."""
    gap = 14
    card = (height - y - gap) / 2
    if card < 50:
        return
    for i in range(2):
        top = y + i * (card + gap)
        dpg.draw_rectangle(
            [0, top], [width, top + card], fill=(22, 25, 31), color=style.LINE,
            rounding=8, parent=parent,
        )
        dpg.draw_text([16, top + 13], f"Visualization {i + 1}", color=style.MUTED, size=15, parent=parent)
        if card > 60:
            dpg.draw_text([16, top + 34], "Reserved for a later tool", color=(95, 102, 116), size=13, parent=parent)
