"""Follow one path from every pixel at the same time.

These are the stages of the single ray mode. The path of the selected pixel is
drawn stronger, to connect the two.
"""

from engine.gui.modes._paths import PathArtist, PathMode, record_paths, sees_light


class Mode(PathMode):
    title = "All rays"
    order = 11
    new_label = "New paths"
    _showing = None

    def reset(self):
        # Selecting another pixel only changes which path stands out.
        showing = self._shown_now()
        if self._showing is None or any(a is not b for a, b in zip(showing, self._showing)):
            self._showing = showing
            super().reset()

    def moved(self):
        self._showing = self._shown_now()
        super().moved()

    def _shown_now(self):
        return self.app.scene, self.app.algorithm_path, self.app.subpixel

    def record(self):
        return record_paths(self.app, range(self.app.scene.camera.pixels), self.seed)

    def draw(self, canvas, screen, side):
        for pixel, stages in enumerate(self.paths):
            if pixel != self.app.pixel:
                over = self._finished(stages) and stages[-1].step.radiance.max() <= 0
                PathArtist(canvas, screen, 0.06, 1.5, 0.15 if over else 0.6).path(
                    stages, self.progress, self.index)
        if self.paths:
            PathArtist(canvas, screen, 0.09, 3).path(
                self.paths[self.app.pixel], self.progress, self.index)

    def _going(self):
        """How many paths take part in the current stage."""
        return sum(any(s.slot == self.index for s in stages) for stages in self.paths)

    def pace(self):
        return 0.4 if self._going() <= 3 else 1.0  # hurry through the last few stragglers

    def _finished(self, stages):
        """True once the timeline has moved past the last ray or direction of a path."""
        return stages[-2].slot < self.index

    def caption(self):
        pixels = len(self.paths)
        if self.index < 0:
            return ("Press the right arrow key to send one ray from every pixel.",
                    "Space plays. Up and down choose the path that stands out.")
        group = self.groups[self.index]
        stage, count = group[0], len(group)
        going = self._going()
        if stage.kind == "trace" and stage.bounce == 0:
            hits = sum(s.hit is not None for s in group)
            return f"A ray leaves every pixel. {hits} of {pixels} hit something.", ""
        if stage.kind == "end":
            lit = sum(s.step.radiance.max() > 0 for s in group)
            return (f"{lit} of {pixels} paths brought back light. The other {pixels - lit} are black.",
                    "This is one sample per pixel. The next one will differ, which is why the image starts noisy.")
        still = f"{going} of {pixels} paths are still going." if going > 1 else "One path is still going."
        words = {
            "lobe": "Each surface has its own distribution of directions.",
            "sample": "Each path picks one direction at random.",
            "shadow": f"Each point checks whether it can see the light. {sum(map(sees_light, group))} of {count} rays reach it.",
            "trace": f"The paths travel on. Bounce {stage.bounce}.",
        }
        return words[stage.kind], still
