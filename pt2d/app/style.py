"""Boilerplate: colors, fonts and the window theme."""

from pathlib import Path

import dearpygui.dearpygui as dpg

BACKGROUND = (17, 19, 24)
SCENE = (25, 28, 35)
CARD = (30, 34, 42)
LINE = (52, 58, 70)
GRID = (36, 40, 49)
TEXT = (228, 231, 237)
MUTED = (139, 147, 162)
ACCENT = (112, 178, 255)
ERROR = (255, 130, 120)

FONT_SIZE = 15

# System fonts, so nothing needs to be bundled. Dear PyGui's own font is the fallback.
_FONTS = [
    "/System/Library/Fonts/SFNS.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/segoeui.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def rgb(color, alpha=1.0):
    """Turn a 0 to 1 color into the 0 to 255 form Dear PyGui draws with."""
    return tuple(int(round(255 * c)) for c in color) + (int(round(255 * alpha)),)


def mix(a, b, t):
    return tuple((1 - t) * x + t * y for x, y in zip(a, b))


def apply():
    for path in _FONTS:
        if Path(path).exists():
            # Load at double size and scale down, which stays sharp on HiDPI screens.
            with dpg.font_registry():
                font = dpg.add_font(path, FONT_SIZE * 2)
            dpg.bind_font(font)
            dpg.set_global_font_scale(0.5)
            break

    with dpg.theme() as theme, dpg.theme_component(dpg.mvAll):
        for target, color in {
            dpg.mvThemeCol_WindowBg: BACKGROUND,
            dpg.mvThemeCol_PopupBg: CARD,
            dpg.mvThemeCol_Text: TEXT,
            dpg.mvThemeCol_FrameBg: CARD,
            dpg.mvThemeCol_FrameBgHovered: LINE,
            dpg.mvThemeCol_FrameBgActive: LINE,
            dpg.mvThemeCol_Button: CARD,
            dpg.mvThemeCol_ButtonHovered: LINE,
            dpg.mvThemeCol_ButtonActive: LINE,
            dpg.mvThemeCol_Header: LINE,
            dpg.mvThemeCol_HeaderHovered: LINE,
            dpg.mvThemeCol_HeaderActive: LINE,
        }.items():
            dpg.add_theme_color(target, color)
        dpg.add_theme_style(dpg.mvStyleVar_WindowPadding, 0, 0)
        dpg.add_theme_style(dpg.mvStyleVar_WindowBorderSize, 0)
        dpg.add_theme_style(dpg.mvStyleVar_FramePadding, 10, 7)
        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 6)
        dpg.add_theme_style(dpg.mvStyleVar_PopupRounding, 6)
    dpg.bind_theme(theme)
