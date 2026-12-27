"""A thin layer over Dear PyGui's plots, so that every chart looks the same."""

import dearpygui.dearpygui as dpg

from engine.gui import style

BLUE = (51, 140, 237)
ORANGE = (231, 102, 36)
GREEN = (0, 168, 136)

_themes = {}  # one theme for each look, shared by all charts


class Chart:
    """A plot with one pair of axes. Add series once, then `set` their data."""

    def __init__(self, parent, width, height, x_label="", y_label="", x_log=False, y_log=False, legend=True):
        self.plot = dpg.add_plot(
            parent=parent, width=int(width), height=int(height), no_menus=True, no_box_select=True,
            no_mouse_pos=True, crosshairs=False,
        )
        if legend:
            dpg.add_plot_legend(parent=self.plot, location=dpg.mvPlot_Location_NorthEast)
        scale = {False: dpg.mvPlotScale_Linear, True: dpg.mvPlotScale_Log10}
        self.x = dpg.add_plot_axis(dpg.mvXAxis, label=x_label, scale=scale[x_log], parent=self.plot)
        self.y = dpg.add_plot_axis(dpg.mvYAxis, label=y_label, scale=scale[y_log], parent=self.plot)
        dpg.bind_item_theme(self.plot, _plot_theme())

    def limits(self, x=None, y=None):
        if x:
            dpg.set_axis_limits(self.x, *map(float, x))
        if y:
            dpg.set_axis_limits(self.y, *map(float, y))

    def line(self, label, color, weight=2.0):
        return self._add(dpg.add_line_series, label, color, weight)

    def steps(self, label, color, weight=2.0):
        return self._add(dpg.add_stair_series, label, color, weight)

    def bars(self, label, color, bar_width):
        return self._add(dpg.add_bar_series, label, color, weight=bar_width)

    def band(self, label, color):
        """A shaded area. Its data is x, the lower edge, and the upper edge."""
        series = dpg.add_shade_series([], [], y2=[], label=label, parent=self.y)
        dpg.bind_item_theme(series, _series_theme(color, 0))
        return series

    def vertical(self, label, color):
        """A line from top to bottom. Its data is just x."""
        series = dpg.add_inf_line_series([], label=label, parent=self.y)
        dpg.bind_item_theme(series, _series_theme(color, 1.5))
        return series

    def _add(self, kind, label, color, weight):
        extra = {"weight": weight} if kind is dpg.add_bar_series else {}
        series = kind([], [], label=label, parent=self.y, **extra)
        dpg.bind_item_theme(series, _series_theme(color, weight))
        return series

    @staticmethod
    def set(series, *data):
        dpg.set_value(series, [[float(v) for v in values] for values in data])


def _made(key):
    return key in _themes and dpg.does_item_exist(_themes[key])


def _series_theme(color, weight):
    key = color, weight
    if not _made(key):
        with dpg.theme() as _themes[key], dpg.theme_component(dpg.mvAll):
            plots = dict(category=dpg.mvThemeCat_Plots)
            dpg.add_theme_color(dpg.mvPlotCol_Line, color, **plots)
            dpg.add_theme_color(dpg.mvPlotCol_Fill, (*color[:3], 60 if weight == 0 else 255), **plots)
            if weight:
                dpg.add_theme_style(dpg.mvPlotStyleVar_LineWeight, weight, **plots)
    return _themes[key]


def _plot_theme():
    if not _made("plot"):
        with dpg.theme() as _themes["plot"], dpg.theme_component(dpg.mvAll):
            plots = dict(category=dpg.mvThemeCat_Plots)
            for target, color in {
                dpg.mvPlotCol_FrameBg: (0, 0, 0, 0),
                dpg.mvPlotCol_PlotBg: (0, 0, 0, 0),
                dpg.mvPlotCol_PlotBorder: (0, 0, 0, 0),
                dpg.mvPlotCol_LegendBg: (*style.CARD, 210),
                dpg.mvPlotCol_LegendBorder: (0, 0, 0, 0),
                dpg.mvPlotCol_LegendText: style.TEXT,
                dpg.mvPlotCol_AxisText: style.MUTED,
                dpg.mvPlotCol_AxisGrid: style.LINE,
            }.items():
                dpg.add_theme_color(target, color, **plots)
            dpg.add_theme_style(dpg.mvPlotStyleVar_PlotPadding, 4, 4, **plots)
            dpg.add_theme_style(dpg.mvPlotStyleVar_LegendPadding, 6, 4, **plots)
            dpg.add_theme_style(dpg.mvPlotStyleVar_MinorAlpha, 0.2, 0, **plots)
            dpg.add_theme_style(dpg.mvPlotStyleVar_MinorTickLen, 0, 0, **plots)
    return _themes["plot"]
