"""The application window: layout, the two menus, and the running render."""

import time
from pathlib import Path

import dearpygui.dearpygui as dpg

from engine.gui import style
from engine.gui.scene_view import draw_scene
from engine.gui.side_panel import draw_panel, show_image
from engine.render import MAX_SAMPLES, AlgorithmError, Render, algorithm_files, load_algorithm
from engine.scene_file import SceneError, load_scene

MARGIN = 20
MIN_PANEL = 340
LABEL = 84  # width of the menu labels
BUTTON = 80
REFRESH = 0.1  # seconds between updates of the image
HEADER = 142  # room for the two menus and description above the panel drawing


class App:
    def __init__(self, scene_path, algorithm_path):
        self.scene_path = Path(scene_path).resolve()
        self.algorithm_path = Path(algorithm_path).resolve()
        self.scene = None
        self.render = None
        self.algorithm_error = ""
        self.stale = True  # set when the scene and algorithm must be read again
        self.last_shown = None  # what the image last showed
        self.next_refresh = 0.0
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
            self._refresh_image()
            dpg.render_dearpygui_frame()
        if self.render:
            self.render.stop()
        dpg.destroy_context()

    def _build(self):
        fixed = dict(no_title_bar=True, no_move=True, no_resize=True, no_scrollbar=True,
                     no_scroll_with_mouse=True, no_collapse=True, no_close=True,
                     no_bring_to_front_on_focus=True)
        with dpg.window(tag="scene_window", **fixed):
            dpg.add_drawlist(100, 100, tag="scene_canvas")
        with dpg.window(tag="panel_window", **fixed):
            for tag, label, pick in (
                ("scene_menu", "Scene", self._pick_scene),
                ("algorithm_menu", "Algorithm", self._pick_algorithm),
            ):
                with dpg.group(horizontal=True, xoffset=LABEL):
                    dpg.add_text(label)
                    with dpg.group(horizontal=True, horizontal_spacing=8):
                        dpg.add_combo([], tag=tag, callback=pick)
                        if tag == "scene_menu":
                            dpg.add_button(label="Reload", tag="reload", width=BUTTON, callback=self._reload)
                dpg.add_spacer(height=2)
            dpg.add_spacer(height=2)
            dpg.add_text("", tag="description", color=style.MUTED)
        with dpg.window(tag="panel_canvas_window", **fixed):
            dpg.add_drawlist(100, 100, tag="panel_canvas")

    # Callbacks run on another thread, so they only leave a note for _update.
    def _pick_scene(self, sender, file_name):
        self.scene_path = self.scene_path.parent / file_name
        self.stale = True

    def _pick_algorithm(self, sender, file_name):
        self.algorithm_path = self.algorithm_path.parent / file_name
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
            self.scene, scene_error = load_scene(self.scene_path), ""
        except SceneError as error:
            self.scene, scene_error = None, str(error)
        dpg.set_value("description", scene_error or self.scene.description)
        dpg.configure_item("description", color=style.ERROR if scene_error else style.MUTED)

        scenes = sorted(self.scene_path.parent.glob("*.toml"))
        dpg.configure_item("scene_menu", items=[p.name for p in scenes])
        dpg.set_value("scene_menu", self.scene_path.name)
        algorithms = algorithm_files(self.algorithm_path.parent)
        dpg.configure_item("algorithm_menu", items=[p.name for p in algorithms])
        dpg.set_value("algorithm_menu", self.algorithm_path.name)
        self._start_render()

    def _start_render(self):
        if self.render:
            self.render.stop()
        self.render, self.algorithm_error = None, ""
        if self.scene is None:
            return
        try:
            radiance = load_algorithm(self.algorithm_path)
            self.render = Render(self.algorithm_path, radiance, self.scene)
        except AlgorithmError as error:
            self.algorithm_error = str(error)

    def _refresh_image(self):
        if self.scene is None or time.monotonic() < self.next_refresh:
            return
        self.next_refresh = time.monotonic() + REFRESH
        error = self.render.error if self.render else self.algorithm_error
        samples = self.render.samples if self.render else 0
        if (samples, error) == self.last_shown:
            return
        self.last_shown = samples, error

        note = f"{samples:,} of {MAX_SAMPLES:,} samples per pixel"
        image = self.render.image if self.render else [[0, 0, 0]] * self.scene.camera.pixels
        show_image(image, error or note)
        dpg.configure_item("image_note", color=style.ERROR if error else style.MUTED)

    def _draw(self, width, height):
        side = max(100, min(height - 2 * MARGIN, width - MIN_PANEL - 3 * MARGIN))
        panel_x = side + 2 * MARGIN
        panel = max(100, width - panel_x - MARGIN)
        top = (height - side) // 2

        dpg.configure_item("scene_window", pos=[MARGIN, top], width=side, height=side)
        dpg.configure_item("scene_canvas", width=side, height=side)
        dpg.configure_item("panel_window", pos=[panel_x, MARGIN], width=panel, height=HEADER)
        dpg.configure_item("scene_menu", width=panel - LABEL - BUTTON - 8)
        dpg.configure_item("algorithm_menu", width=panel - LABEL)
        dpg.configure_item("description", wrap=panel)
        canvas_height = max(100, height - 2 * MARGIN - HEADER)
        dpg.configure_item("panel_canvas_window", pos=[panel_x, MARGIN + HEADER], width=panel, height=canvas_height)
        dpg.configure_item("panel_canvas", width=panel, height=canvas_height)

        dpg.delete_item("scene_canvas", children_only=True)
        dpg.delete_item("panel_canvas", children_only=True)
        if self.scene:
            draw_scene("scene_canvas", self.scene, side)
            draw_panel("panel_canvas", self.scene, panel, canvas_height)
            self.last_shown = None  # the image was just redrawn blank
