"""The two boxes under the image. Each file in this folder is one entry in their menus.

To add a panel, add a file with a class named Panel:

    from engine.gui.panels import BasePanel

    class Panel(BasePanel):
        title = "Name in the menu"

        def build(self, parent, width, height):
            ...  # add Dear PyGui items to `parent`: a drawlist, a plot, anything

        def update(self):
            ...  # optional: refresh what build() made

`build` runs again whenever the scene, the algorithm or the window size changes.
`update` runs about ten times a second. Read the current state from `self.app`,
whose fields are listed in engine/gui/window.py.
"""

from engine.gui.plugins import find


class BasePanel:
    title = ""

    def __init__(self, app):
        self.app = app

    def build(self, parent, width, height):
        pass

    def update(self):
        pass


def panel_classes():
    """All of the panels, as {title: class}."""
    return find(__name__, "Panel")
