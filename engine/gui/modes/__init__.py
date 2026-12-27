"""Ways to use the scene view. Each file in this folder is one entry in the Mode menu.

To add a mode, add a file with a class named Mode:

    from engine.gui.modes import BaseMode

    class Mode(BaseMode):
        title = "Name in the menu"
        toolbar_height = 36  # 0 if there is no toolbar

        def build_toolbar(self, parent, width):
            ...  # add Dear PyGui buttons and sliders to `parent`

        def draw(self, canvas, screen, side):
            ...  # draw over the scene. screen((x, y)) gives a position to draw at

        def update(self):
            ...  # runs every frame. Call self.app.redraw() to have draw() run again

        def key(self, name):
            ...  # "left", "right", "up", "down" or "space". Return True if used

        def image(self):
            ...  # to show another image than the rendered one, return (image, note)

Callbacks of buttons run on another thread. Wrap what they do in
`self.app.later(function)`, which runs it on the main thread. Start again from
the beginning in `reset`, which runs when the scene, algorithm or pixel changes.
When a moving scene goes to another frame, `moved` runs instead. It calls `reset`
unless you give it something else to do.

The space bar plays and pauses a moving scene, unless the mode uses it.
"""

from engine.gui.plugins import find


class BaseMode:
    title = ""
    toolbar_height = 0

    def __init__(self, app):
        self.app = app

    def reset(self):
        pass

    def moved(self):
        self.reset()

    def build_toolbar(self, parent, width):
        pass

    def draw(self, canvas, screen, side):
        pass

    def update(self):
        pass

    def key(self, name):
        return False

    def image(self):
        return None


def mode_classes():
    """All of the modes, as {title: class}."""
    return find(__name__, "Mode")
