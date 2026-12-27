"""Watch one pixel settle: its average after 1 sample, 2 samples, and so on.

The shaded band is the average plus and minus twice the expected error. About
95% of the time, the exact answer is inside it. (It is not reliable for the
first few samples, or while a pixel has not found any light yet.)
"""

import dearpygui.dearpygui as dpg

from engine.gui.charts import BLUE, ORANGE, Chart
from engine.gui import style
from engine.gui.panels._keep import KeepPanel
from engine.noise import convergence
from engine.render import MAX_SAMPLES

SETTLED = 16  # the vertical axis fits the band from this many samples on


class Panel(KeepPanel):
    title = "One pixel: average"
    order = 20

    def curves(self):
        return convergence(self.app.render.history(self.app.pixel))

    def build(self, parent, width, height):
        self.build_bar(parent)
        self.chart = chart = Chart(parent, width, height - self.BAR, x_label="samples", x_log=True)
        chart.limits(x=(1, MAX_SAMPLES), y=(0, 1))
        self.band = chart.band("likely range", BLUE)
        self.old = chart.line("##kept", style.MUTED, 1.0)
        self.final = chart.line("latest average", ORANGE, 1.0)
        self.average = chart.line("average so far", BLUE)
        self.showing, self.top = None, 0

    def update(self):
        render = self.app.render
        if render is None or render.samples < 2:
            return
        if self.showing != (render, self.app.pixel):
            self.showing, self.top = (render, self.app.pixel), 0
        counts, average, error = self.curves()
        low, high = average - 2 * error, average + 2 * error
        self.chart.set(self.average, counts, average)
        self.chart.set(self.band, counts, low, high)
        self.chart.set(self.final, [1, MAX_SAMPLES], [average[-1]] * 2)
        old = self.kept[:2] if self.kept else ([], [])
        self.chart.set(self.old, *old)
        dpg.set_item_label(self.old, self.kept_name if self.kept else "##kept")
        dpg.set_value(self.note, f"Pixel {self.app.pixel}: {average[-1]:.3f}, give or take {2 * error[-1]:.3f}")

        later = counts >= min(SETTLED, counts[-1])
        top = 1.1 * max(high[later].max(), 1e-3)
        if top > self.top:
            self.top = top
            self.chart.limits(y=(0, top))
