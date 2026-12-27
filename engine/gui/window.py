"""The application window: layout, menus, and the state that everything shares.

Panels (engine/gui/panels/) and modes (engine/gui/modes/) are given the App, and
can read these fields:

    scene           the Scene being shown, or None if its file has an error
    algorithm_path  the algorithm file
    render          the Render being shown: image, samples, error. Can be None
    playback        frame, frames and playing, for scenes that move
    pixel           the selected pixel, changed by clicking on the image
    subpixel        True if rays go through random spots in their pixel
"""

import queue
import time
from pathlib import Path

import dearpygui.dearpygui as dpg

from engine.gui import image_strip, style
from engine.gui.modes import mode_classes
from engine.gui.panels import panel_classes
from engine.gui.playback import Playback
from engine.gui.scene_view import draw_scene, to_screen
from engine.render import (
    MAX_SAMPLES, AlgorithmError, Render, Renderer, algorithm_files, load_algorithm,
)
from engine.scene_file import SceneError, load_frames

MARGIN = 20
MIN_PANEL = 340
LABEL = 84  # width of the menu labels
BUTTON = 80
REFRESH = 0.1  # seconds between updates of the image and panels
HEADER = 202  # room for the menus and description, without a mode's toolbar
PLAYBACK = 46  # room for the play button, when the scene moves
GAP = 14
CARD_HEADER = 44
MIN_CARD = 90
KEYS = {"left": dpg.mvKey_Left, "right": dpg.mvKey_Right, "up": dpg.mvKey_Up,
        "down": dpg.mvKey_Down, "space": dpg.mvKey_Spacebar}


class App:
    def __init__(self, scene_path, algorithm_path):
        self.scene_path = Path(scene_path).resolve()
        self.algorithm_path = Path(algorithm_path).resolve()
        self.scene = None
        self.render = None
        self.pixel = None
        self.subpixel = True
        self.playback = Playback(1, 1)

        self._scenes = []  # one per frame
        self._renders = []  # one per frame, made when first needed
        self._radiance = None
        self._algorithm_error = ""
        self._renderer = Renderer()
        self._todo = queue.SimpleQueue()  # what callbacks asked for
        self._size = None
        self._side = 0
        self._strip = None
        self._shown = None  # what the image last showed
        self._next_refresh = 0.0

        self._modes = {title: kind(self) for title, kind in mode_classes().items()}
        self.mode = next(iter(self._modes.values()))
        self._panel_kinds = panel_classes()
        titles = list(self._panel_kinds)
        self._panels = [self._panel_kinds[titles[0]](self), self._panel_kinds["Empty"](self)]

    # ---- for panels and modes ------------------------------------------------

    def later(self, action):
        """Run a function on the main thread. Safe to call from any callback."""
        self._todo.put(action)

    def redraw(self):
        """Draw the mode's part of the scene view again."""
        dpg.delete_item("mode_layer", children_only=True)
        if self.scene:
            self.mode.draw("mode_layer", to_screen(self._side), self._side)

    def select_pixel(self, pixel):
        pixel = min(max(pixel, 0), self.scene.camera.pixels - 1)
        if pixel != self.pixel:
            self.pixel = pixel
            self._strip.select(pixel)
            self.mode.reset()
            self.redraw()

    # ---- running -------------------------------------------------------------

    def run(self):
        dpg.create_context()
        dpg.create_viewport(title="2DPT", width=1440, height=900, min_width=800, min_height=560,
                            clear_color=style.BACKGROUND)
        style.apply()
        self._build()
        dpg.setup_dearpygui()
        dpg.show_viewport()
        dpg.maximize_viewport()
        self._load()
        while dpg.is_dearpygui_running():
            self._update()
            dpg.render_dearpygui_frame()
        self._renderer.current = None
        dpg.destroy_context()

    def _update(self):
        while not self._todo.empty():
            self._todo.get()()
        size = dpg.get_viewport_client_width(), dpg.get_viewport_client_height()
        if size != self._size:
            self._size = size
            self._layout()
        if self.scene is None:
            return
        self.playback.advance()
        if self.scene is not self._scenes[self.playback.frame]:
            self._show_frame()
        self._pick_pixel()
        self.mode.update()
        if time.monotonic() >= self._next_refresh:
            self._next_refresh = time.monotonic() + REFRESH
            self._show_image()
            for panel in self._panels:
                panel.update()
        elif self.playback.playing:  # each frame is brief, so show every new sample
            self._show_image()

    def _pick_pixel(self):
        if dpg.is_mouse_button_down(dpg.mvMouseButton_Left) and dpg.is_item_hovered("image_canvas"):
            mouse, corner = dpg.get_mouse_pos(local=False), dpg.get_item_rect_min("image_canvas")
            pixel = self._strip.pixel_at(mouse[0] - corner[0], mouse[1] - corner[1])
            if pixel is not None:
                self.select_pixel(pixel)

    def _show_image(self):
        instead = self.mode.image()
        if instead:
            self._strip.show(*instead)
            self._shown = None
            return
        error = self.render.error if self.render else self._algorithm_error
        samples = self.render.samples if self.render else 0
        if (self.render, samples, error) == self._shown:
            return
        if self.playback.playing and samples == 0 and not error:
            return  # keep the last frame's image until there is a new one, or it flashes black
        self._shown = self.render, samples, error
        image = self.render.image if self.render else [[0, 0, 0]] * self.scene.camera.pixels
        note = f"{samples:,} of {MAX_SAMPLES:,} samples per pixel"
        self._strip.show(image, error or note, is_error=bool(error))

    # ---- loading -------------------------------------------------------------

    def _load(self):
        """Read the scene and algorithm files, and start again."""
        try:
            self._scenes, duration = load_frames(self.scene_path)
            self.playback = Playback(len(self._scenes), duration)
            self.scene, error = self._scenes[0], ""
        except SceneError as problem:
            self._scenes, self.playback = [], Playback(1, 1)
            self.scene, error = None, str(problem)
        dpg.set_value("description", error or self.scene.description)
        dpg.configure_item("description", color=style.ERROR if error else style.MUTED)

        scenes = sorted(self.scene_path.parent.glob("*.toml"))
        dpg.configure_item("scene_menu", items=[p.name for p in scenes])
        dpg.set_value("scene_menu", self.scene_path.name)
        algorithms = algorithm_files(self.algorithm_path.parent)
        dpg.configure_item("algorithm_menu", items=[p.name for p in algorithms])
        dpg.set_value("algorithm_menu", self.algorithm_path.name)

        if self.scene:
            pixels = self.scene.camera.pixels
            self.pixel = pixels // 2 if self.pixel is None else min(self.pixel, pixels - 1)
        self._start_render()
        self.mode.reset()
        if self._size:
            self._layout()

    def _start_render(self):
        self._radiance, self._algorithm_error = None, ""
        self._renders = [None] * len(self._scenes)
        try:
            self._radiance = load_algorithm(self.algorithm_path)
        except AlgorithmError as error:
            self._algorithm_error = str(error)
        self._resume_render()

    def _resume_render(self):
        """Work on the image of the current frame, from wherever it had got to."""
        self.render = None
        if self.scene and self._radiance:
            frame = self.playback.frame
            if self._renders[frame] is None:
                self._renders[frame] = Render(
                    self.algorithm_path, self._radiance, self.scene, self.subpixel
                )
            self.render = self._renders[frame]
        self._renderer.current = self.render

    def _show_frame(self):
        self.scene = self._scenes[self.playback.frame]
        self._resume_render()
        dpg.delete_item("scene_layer", children_only=True)
        draw_scene("scene_layer", self.scene, self._side)
        dpg.set_value("frame", self.playback.frame)
        self._next_refresh = 0.0  # show the new image right away
        self.mode.moved()
        self.redraw()

    def _toggle_play(self):
        self.playback.toggle()
        self._label_play()

    def _label_play(self):
        dpg.configure_item("play", label="Pause" if self.playback.playing else "Play")

    # ---- callbacks: these run on another thread, so they only leave a note ----

    def _pick_scene(self, sender, name):
        def change():
            self.scene_path = self.scene_path.parent / name
            self._load()
        self.later(change)

    def _pick_algorithm(self, sender, name):
        def change():
            self.algorithm_path = self.algorithm_path.parent / name
            self._load()
        self.later(change)

    def _pick_mode(self, sender, title):
        def change():
            self.mode = self._modes[title]
            self.mode.reset()
            self._layout()
        self.later(change)

    def _pick_panel(self, sender, title, slot):
        def change():
            self._panels[slot] = self._panel_kinds[title](self)
            self._layout()
        self.later(change)

    def _pick_sampling(self, sender, on):
        def change():
            self.subpixel = on
            self._start_render()
            self.mode.reset()
            self.redraw()
        self.later(change)

    def _pick_frame(self, sender, frame):
        def change():
            self.playback.go_to(frame)
            self._label_play()
        self.later(change)

    def _reload(self):
        self.later(self._load)

    def _press(self, sender, code):
        for name, key in KEYS.items():
            if code == key:
                self.later(lambda name=name: self._key(name))

    def _key(self, name):
        if self.scene and not self.mode.key(name) and name == "space":
            self._toggle_play()

    # ---- widgets and layout --------------------------------------------------

    def _build(self):
        fixed = dict(no_title_bar=True, no_move=True, no_resize=True, no_scrollbar=True,
                     no_scroll_with_mouse=True, no_collapse=True, no_close=True,
                     no_bring_to_front_on_focus=True, min_size=[1, 1])
        with dpg.window(tag="scene_window", **fixed):
            with dpg.drawlist(100, 100, tag="scene_canvas"):
                dpg.add_draw_layer(tag="scene_layer")
                dpg.add_draw_layer(tag="mode_layer")

        with dpg.theme(tag="menu_theme"), dpg.theme_component(dpg.mvAll):
            # Without this, the last entry of an open menu is cut off.
            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 8, 8)
        with dpg.window(tag="menu_window", **fixed):
            self._menu("scene_menu", "Scene", self._pick_scene,
                       lambda: dpg.add_button(label="Reload", width=BUTTON, callback=self._reload))
            self._menu("algorithm_menu", "Algorithm", self._pick_algorithm)
            self._menu("mode_menu", "Mode", self._pick_mode)
            dpg.configure_item("mode_menu", items=list(self._modes))
            dpg.set_value("mode_menu", self.mode.title)
            dpg.add_checkbox(label="Sample all over each pixel", tag="subpixel",
                             default_value=self.subpixel, callback=self._pick_sampling)
            dpg.add_spacer(height=4)
            dpg.add_text("", tag="description")
        with dpg.window(tag="playback_window", **fixed), dpg.group(horizontal=True, xoffset=LABEL + 8):
            dpg.add_button(label="Play", tag="play", width=LABEL,
                           callback=lambda: self.later(self._toggle_play))
            dpg.add_slider_int(tag="frame", format="", callback=self._pick_frame)
        with dpg.window(tag="toolbar_window", **fixed):
            dpg.add_group(tag="toolbar")
        with dpg.window(tag="image_window", **fixed):
            dpg.add_drawlist(100, image_strip.HEIGHT, tag="image_canvas")

        with dpg.theme() as card, dpg.theme_component(dpg.mvAll):
            dpg.add_theme_color(dpg.mvThemeCol_WindowBg, style.SCENE)
            dpg.add_theme_style(dpg.mvStyleVar_WindowRounding, 8)
            dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 12, 8)
        for slot, panel in enumerate(self._panels):
            with dpg.window(tag=f"card_{slot}", **fixed):
                dpg.add_combo(list(self._panel_kinds), default_value=panel.title, width=220,
                              height_mode=dpg.mvComboHeight_Largest,
                              callback=self._pick_panel, user_data=slot)
                dpg.add_group(tag=f"card_body_{slot}")
            dpg.bind_item_theme(f"card_{slot}", card)

        with dpg.handler_registry():
            dpg.add_key_press_handler(callback=self._press)

    def _menu(self, tag, label, callback, extra=None):
        with dpg.group(horizontal=True, xoffset=LABEL):
            dpg.add_text(label)
            with dpg.group(horizontal=True, horizontal_spacing=8):
                dpg.add_combo([], tag=tag, callback=callback, height_mode=dpg.mvComboHeight_Largest)
                dpg.bind_item_theme(tag, "menu_theme")
                if extra:
                    extra()
        dpg.add_spacer(height=2)

    def _layout(self):
        """Place everything for the current window size, and draw it all again."""
        width, height = self._size
        side = self._side = max(100, min(height - 2 * MARGIN, width - MIN_PANEL - 3 * MARGIN))
        x = side + 2 * MARGIN
        panel = max(100, width - x - MARGIN)

        dpg.configure_item("scene_window", pos=[MARGIN, (height - side) // 2], width=side, height=side)
        dpg.configure_item("scene_canvas", width=side, height=side)
        dpg.configure_item("scene_menu", width=panel - LABEL - BUTTON - 8)
        dpg.configure_item("algorithm_menu", width=panel - LABEL)
        dpg.configure_item("mode_menu", width=panel - LABEL)
        dpg.configure_item("description", wrap=panel)

        y = MARGIN
        toolbar = self.mode.toolbar_height
        playback = PLAYBACK if self.playback.frames > 1 else 0
        self._label_play()
        dpg.configure_item("frame", max_value=max(self.playback.frames - 1, 1), width=panel - LABEL - 8)
        dpg.set_value("frame", self.playback.frame)
        for window, tall in (("menu_window", HEADER), ("playback_window", playback),
                             ("toolbar_window", toolbar),
                             ("image_window", image_strip.HEIGHT)):
            dpg.configure_item(window, pos=[x, y], width=panel, height=max(tall, 1), show=tall > 0)
            y += tall
        dpg.configure_item("image_canvas", width=panel)

        room = height - MARGIN - y - GAP
        slots = 2 if (room - GAP) / 2 >= MIN_CARD else 1
        card = max(MIN_CARD, (room - (slots - 1) * GAP) // slots)
        for slot in range(2):
            dpg.configure_item(f"card_{slot}", pos=[x, y + GAP + slot * (card + GAP)],
                               width=panel, height=card, show=slot < slots)
        self._draw_all(side, panel, card)

    def _draw_all(self, side, panel, card):
        for item in ("scene_layer", "mode_layer", "toolbar", "image_canvas", "card_body_0", "card_body_1"):
            dpg.delete_item(item, children_only=True)
        if self.scene is None:
            return
        draw_scene("scene_layer", self.scene, side)
        self.mode.build_toolbar("toolbar", panel)
        self._strip = image_strip.ImageStrip("image_canvas", self.scene.camera.pixels, panel)
        self._strip.select(self.pixel)
        self._shown = None
        for slot, current in enumerate(self._panels):
            current.build(f"card_body_{slot}", panel - 24, card - CARD_HEADER - 8)
        self.redraw()
