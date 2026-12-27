"""What did the samples of one pixel actually return?

A basic path tracer mostly returns black and now and then something bright.
That is why it is noisy. Better algorithms return many similar values instead.
A control variate can even return negative ones, to correct a guess that was too
bright.
"""

import dearpygui.dearpygui as dpg
import numpy as np

from engine.gui import style
from engine.gui.charts import BLUE, ORANGE, Chart
from engine.gui.panels import BasePanel

BINS = 40


class Panel(BasePanel):
    title = "One pixel: its samples"
    order = 22

    def build(self, parent, width, height):
        self.note = dpg.add_text("", color=style.MUTED, parent=parent)
        self.chart = Chart(parent, width, height - 26, x_label="brightness of a sample (black ones left out)",
                           y_label="% of samples")
        self.bars = None
        self.average = self.chart.vertical("average", ORANGE)

    def update(self):
        render = self.app.render
        if render is None or render.samples < 2:
            return
        values = np.array(render.history(self.app.pixel))
        lit = values[values != 0]
        black = 100 * (1 - len(lit) / len(values))
        dpg.set_value(self.note, f"Pixel {self.app.pixel}: {black:.1f}% of {len(values):,} samples are black. "
                                 f"The average is {values.mean():.3f}")
        self.chart.set(self.average, [values.mean()])
        if self.bars:
            dpg.delete_item(self.bars)
            self.bars = None
        if len(lit) == 0:
            self.chart.limits(x=(0, 1), y=(0, 1))
            return
        low, top = 1.05 * min(lit.min(), 0), 1.05 * max(lit.max(), 0)
        counts, edges = np.histogram(lit, bins=BINS, range=(low, top))
        share = 100 * counts / len(values)
        self.bars = self.chart.bars("lit samples", BLUE, 0.85 * (top - low) / BINS)
        self.chart.set(self.bars, (edges[:-1] + edges[1:]) / 2, share)
        self.chart.limits(x=(low, top), y=(0, 1.15 * share.max()))
