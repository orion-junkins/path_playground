"""What every mode that plays step by step shares: the arrow keys, buttons and timing.

A mode gives a list of groups in `make_groups`. One press of the right arrow key
shows the next group, and everything in it moves at the same time. Each member of
a group needs two fields:

    slot     the number of its group
    seconds  how long it moves for
"""

import time

import dearpygui.dearpygui as dpg
import numpy as np

from engine.gui import style
from engine.gui.modes import BaseMode
from engine.render import AlgorithmError

PAUSE = 0.4  # between steps while playing
LAST_PAUSE = 1.4  # after the last step


class StepMode(BaseMode):
    toolbar_height = 142
    play_labels = "Play steps", "Pause"

    def __init__(self, app):
        super().__init__(app)
        self.playing = False
        self.groups, self.error = [], ""
        self.index = -1  # the group being shown; -1 is before the first
        self._began = 0.0
        self._moving = False
        self._caption = self._details = None

    # ---- for each mode to fill in --------------------------------------------

    def make_groups(self):
        """Work out all of the steps, and return them as a list of groups."""
        raise NotImplementedError

    def caption(self):
        """Return what is happening now, as (sentence, smaller details)."""
        raise NotImplementedError

    def pace(self):
        """How much time the current step takes, compared to normal."""
        return 1.0

    def at_end(self):
        """What going forward from the last step does."""
        self.playing = False
        self._show_words()

    def buttons(self):
        """More buttons for the toolbar, as {label: function}."""
        return {}

    # ---- playing -------------------------------------------------------------

    def reset(self):
        self.playing = False
        self._load()

    def moved(self):
        """Keep the place in the steps when the scene moves to another frame."""
        index, began, playing = self.index, self._began, self.playing
        at_end = index >= 0 and index == len(self.groups) - 1
        self._load()
        last = len(self.groups) - 1
        self._go(last if at_end else min(index, last), animate=False)
        if self.index == index:
            self._began = began
        self.playing = playing and bool(self.groups)
        self._show_words()

    def _load(self, index=-1):
        self.groups, self.error = [], ""
        try:
            self.groups = self.make_groups()
        except Exception as error:  # a mistake in an algorithm should not end the app
            self.playing = False
            self.error = str(error) if isinstance(error, AlgorithmError) else (
                f"{self.source().name}: {type(error).__name__}: {error}")
        self._go(index)

    def source(self):
        """The file to name if something goes wrong."""
        return self.app.algorithm_path

    def _go(self, index, animate=True):
        self.index = index
        self._began = time.monotonic() if animate and index >= 0 else -np.inf
        self._moving = True
        self._show_words()

    @property
    def arrived(self):
        """True once the current step has finished moving."""
        return time.monotonic() - self._began >= self._seconds()

    def _seconds(self):
        if self.index < 0:
            return 0
        return self.pace() * max(member.seconds for member in self.groups[self.index])

    def forward(self):
        if self.index + 1 < len(self.groups):
            self._go(self.index + 1)
        elif self.groups:
            self.at_end()

    def back(self):
        if self.index >= 0:
            self._go(self.index - 1, animate=False)

    def play_or_pause(self):
        self.playing = not self.playing and bool(self.groups)
        if self.playing and self.index < 0:
            self.forward()
        self._show_words()

    def key(self, name):
        if name in ("up", "down"):  # pixel 0 is at the top of the view
            self.app.select_pixel(self.app.pixel + (1 if name == "down" else -1))
            return True
        action = {"right": self.forward, "left": self.back, "space": self.play_or_pause}.get(name)
        if action is None:
            return False
        if name == "left":
            self.playing = False
        action()
        return True

    def update(self):
        if not self.groups:
            return
        since = time.monotonic() - self._began
        if self._moving:
            self._moving = since < self._seconds()
            self.app.redraw()
            if not self._moving:
                self._show_words()  # some words wait until everything has arrived
        elif self.playing:
            last = self.index == len(self.groups) - 1
            if since > self._seconds() + (LAST_PAUSE if last else PAUSE * self.pace()):
                self.forward()

    def progress(self, member):
        """How much of a member of a group to show, from 0 to 1."""
        if member.slot != self.index:
            return float(member.slot < self.index)
        return float(np.clip((time.monotonic() - self._began) / (self.pace() * member.seconds), 0, 1))

    # ---- toolbar -------------------------------------------------------------

    def build_toolbar(self, parent, width):
        def button(label, action, **more):
            return dpg.add_button(label=label, callback=lambda: self.app.later(action), **more)

        with dpg.group(horizontal=True, horizontal_spacing=8, parent=parent):
            button("Back", lambda: self.key("left"))
            button("Next", lambda: self.key("right"))
            self._play = button(self.play_labels[0], self.play_or_pause, width=96)
            for label, action in self.buttons().items():
                button(label, action)
        dpg.add_spacer(height=4, parent=parent)
        self._caption = dpg.add_text("", wrap=width, parent=parent)
        self._details = dpg.add_text("", wrap=width, color=style.MUTED, parent=parent)
        self._show_words()

    def _show_words(self):
        if not self._caption or not dpg.does_item_exist(self._caption):
            return
        sentence, details = (self.error, "") if self.error else self.caption()
        dpg.set_value(self._caption, sentence)
        dpg.configure_item(self._caption, color=style.ERROR if self.error else style.TEXT)
        dpg.set_value(self._details, details)
        dpg.configure_item(self._play, label=self.play_labels[self.playing])


def ease(t):
    """Turn steady progress from 0 to 1 into a smooth start and stop."""
    return t * t * (3 - 2 * t)
