"""Boilerplate: the application window, its layout, and scene switching."""

from pathlib import Path

import dearpygui.dearpygui as dpg

from pt2d.app import style
from pt2d.app.scene_file import SceneError, load_scene
from pt2d.app.scene_view import draw_scene
from pt2d.app.side_panel import draw_panel

MARGIN = 20
MIN_PANEL = 340
HEADER = 106  # room for the scene picker and description above the panel drawing


class App:
    def __init__(self, scene_path):
        self.path = Path(scene_path).resolve()
        self.scene = None
        self.error = ""
        self.stale = True  # set when the scene must be read again
        self.size = None

    def run(self):
        dpg.create_context()
        dpg.create_viewport(title="2DPT", width=1440, height=900, min_width=800, min_height=560,
                            clear_color=style.BACKGROUND)
        style.apply()
        self._build()
        dpg.setup_dearpygui()
        dpg.show_viewport()
        dpg.maximize_viewport()
        while dpg.is_dearpygui_running():
            self._update()
            dpg.render_dearpygui_frame()
        dpg.destroy_context()

    def _build(self):
        fixed = dict(no_title_bar=True, no_move=True, no_resize=True, no_scrollbar=True,
                     no_scroll_with_mouse=True, no_collapse=True, no_close=True,
                     no_bring_to_front_on_focus=True)
        with dpg.window(tag="scene_window", **fixed):
            dpg.add_drawlist(100, 100, tag="scene_canvas")
        with dpg.window(tag="panel_window", **fixed):
            with dpg.group(horizontal=True):
                dpg.add_combo([], tag="picker", callback=self._pick)
                dpg.add_button(label="Reload", tag="reload", width=80, callback=self._reload)
            dpg.add_spacer(height=6)
            dpg.add_text("", tag="description", color=style.MUTED)
        with dpg.window(tag="panel_canvas_window", **fixed):
            dpg.add_drawlist(100, 100, tag="panel_canvas")

    # Callbacks run on another thread, so they only leave a note for _update.
    def _pick(self, sender, file_name):
        self.path = self.path.parent / file_name
        self.stale = True

    def _reload(self):
        self.stale = True

    def _update(self):
        size = dpg.get_viewport_client_width(), dpg.get_viewport_client_height()
        if not self.stale and size == self.size:
            return
        if self.stale:
            self.stale = False
            self._load()
        self.size = size
        self._draw(*size)

    def _load(self):
        try:
            self.scene, self.error = load_scene(self.path), ""
        except SceneError as error:
            self.scene, self.error = None, str(error)
        files = sorted(p.name for p in self.path.parent.glob("*.toml"))
        dpg.configure_item("picker", items=files)
        dpg.set_value("picker", self.path.name)
        dpg.set_value("description", self.error or self.scene.description)
        dpg.configure_item("description", color=style.ERROR if self.error else style.MUTED)

    def _draw(self, width, height):
        side = max(100, min(height - 2 * MARGIN, width - MIN_PANEL - 3 * MARGIN))
        panel_x = side + 2 * MARGIN
        panel = max(100, width - panel_x - MARGIN)
        top = (height - side) // 2

        dpg.configure_item("scene_window", pos=[MARGIN, top], width=side, height=side)
        dpg.configure_item("scene_canvas", width=side, height=side)
        dpg.configure_item("panel_window", pos=[panel_x, MARGIN], width=panel, height=HEADER)
        dpg.configure_item("picker", width=panel - 88)
        dpg.configure_item("description", wrap=panel)
        canvas_height = max(100, height - 2 * MARGIN - HEADER)
        dpg.configure_item("panel_canvas_window", pos=[panel_x, MARGIN + HEADER], width=panel, height=canvas_height)
        dpg.configure_item("panel_canvas", width=panel, height=canvas_height)

        dpg.delete_item("scene_canvas", children_only=True)
        dpg.delete_item("panel_canvas", children_only=True)
        if self.scene:
            draw_scene("scene_canvas", self.scene, side)
            draw_panel("panel_canvas", self.scene, panel, canvas_height)
