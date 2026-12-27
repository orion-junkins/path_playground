"""How fast does the noise in one pixel fade?

Both axes are logarithmic, so "four times the samples, half the error" is a
straight line. The expected error follows it. The actual error jumps around, as
it is luck, but it goes down at the same pace.

Nobody knows the exact answer, so the actual error is measured against the
latest average. That is only fair for much smaller sample counts, so the curve
stops at a quarter of them.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.gui import style
from engine.gui.charts import BLUE, ORANGE, Chart
from engine.gui.panels._keep import KeepPanel
from engine.noise import convergence
from engine.render import MAX_SAMPLES

DECADES = 4


class Panel(KeepPanel):
    title = "One pixel: error"
    order = 21

    def build(self, parent, width, height):
        self.build_bar(parent)
        self.chart = chart = Chart(
            parent, width, height - self.BAR, x_label="samples", x_log=True, y_log=True
        )
        chart.limits(x=(1, MAX_SAMPLES))
        self.old = chart.line("##kept", style.MUTED, 1.0)
        self.actual = chart.line("actual error", ORANGE, 1.5)
        self.expected = chart.line("expected error", BLUE)
        self.showing, self.top = None, None  # the pixel, and the top of the axis

    def update(self):
        render = self.app.render
        if render is None or render.samples < 2:
            return
        if self.showing != self.app.pixel:
            self.showing, self.top = self.app.pixel, None
        counts, average, error = convergence(render.history(self.app.pixel))
        # Without at least one bright and one dark sample there is no estimate yet.
        known = error > 0
        self.chart.set(self.expected, counts[known], error[known])
        early = known & (counts <= counts[-1] / 4)
        self.chart.set(self.actual, counts[early], np.maximum(abs(average - average[-1])[early], 1e-30))
        old_counts, old_error = np.zeros(0), np.zeros(0)
        if self.kept:
            old_counts, _, old_error = convergence(self.kept.history(self.app.pixel))
        self.chart.set(self.old, old_counts[old_error > 0], old_error[old_error > 0])
        dpg.set_item_label(self.old, self.kept_label)
        dpg.set_value(self.note, self._describe(counts[-1], error[-1]))

        highest = max(error.max(), old_error.max(initial=0))
        if highest > 0:  # keep the axis still, unless the curve would leave it at the top
            self.top = max(int(np.ceil(np.log10(highest))), -99 if self.top is None else self.top)
        top = self.top or 0
        self.chart.limits(y=(10.0 ** (top - DECADES), 10.0**top))

    def _describe(self, count, error):
        if error == 0:
            return f"Pixel {self.app.pixel}: every sample is the same so far"
        return f"Pixel {self.app.pixel}: {error:.2g} after {count:,}. Half that takes {4 * count:,}"
