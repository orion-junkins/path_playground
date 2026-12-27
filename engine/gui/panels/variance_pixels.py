"""How noisy is each pixel, while the image converges?

A pixel is the average of many random samples. If single samples have variance
V, the average of N of them has variance V / N. So the upper curve settles and
stays where it is, and the lower one keeps falling. A better algorithm lowers
the upper curve. More samples only lower the other one.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.gui import style
from engine.gui.charts import BLUE, ORANGE, Chart
from engine.gui.panels._keep import KeepPanel

DECADES = 8  # powers of ten shown on the vertical axis


class Panel(KeepPanel):
    title = "Variance of every pixel"
    order = 10

    @staticmethod
    def curves(render):
        return render.variance, render.variance / max(render.samples, 1)

    def build(self, parent, width, height):
        self.build_bar(parent)
        self.chart = chart = Chart(parent, width, height - self.BAR, x_label="pixel", y_log=True)
        chart.limits(x=(0, self.app.scene.camera.pixels))
        self.old_single = chart.steps("##old_single", style.MUTED, 1.0)
        self.old_average = chart.steps("##kept", style.MUTED, 1.0)
        self.single = chart.steps("one sample", ORANGE)
        self.average = chart.steps("average so far", BLUE)
        self.marker = chart.vertical("##pixel", style.ACCENT)
        self.top = None

    def update(self):
        render = self.app.render
        if render is None or render.samples < 2:
            return
        single, average = self.curves(render)
        kept = self.curves(self.kept) if self.kept else None
        for series, values in ((self.single, single), (self.average, average)):
            self._show(series, values)
        for series, values in zip((self.old_single, self.old_average), kept or ([], [])):
            self._show(series, values)
        dpg.set_item_label(self.old_average, self.kept_label)
        self._fit(max(single.max(), kept[0].max() if kept else 0))

        pixel = self.app.pixel
        self.chart.set(self.marker, [pixel + 0.5])
        dpg.set_value(self.note, f"Pixel {pixel}: one sample {single[pixel]:.2g}, "
                                 f"average of {render.samples:,}: {average[pixel]:.2g}")

    def _show(self, series, values):
        # A variance of 0 has no place on this axis, so it is drawn below the edge.
        values = np.maximum(values, 1e-30)
        self.chart.set(series, range(len(values) + 1), [*values, values[-1]] if len(values) else [])

    def _fit(self, highest):
        """Keep the axis still, unless the curve would leave it at the top."""
        top = int(np.ceil(np.log10(highest or 1) + 0.3))
        if self.top is None or top > self.top:
            self.top = top
            self.chart.limits(y=(10.0 ** (top - DECADES), 10.0**top))
