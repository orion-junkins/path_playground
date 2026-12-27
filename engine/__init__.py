"""The nitty gritty: how this particular 2D engine works underneath.

You do not need any of this to understand the renderers in core/.

    intersect.py   finds what a ray hits
    color.py       converts between screen colors and amounts of light
    scene_file.py  reads .toml scene files
    render.py      loads an algorithm and runs it in the background
    record.py      records one path of an algorithm, so it can be drawn
    gui/           the window and everything drawn in it
"""
