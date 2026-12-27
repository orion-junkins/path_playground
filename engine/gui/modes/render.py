"""The plain view: just the scene."""

from engine.gui.modes import BaseMode


class Mode(BaseMode):
    title = "Render"
    order = 0
