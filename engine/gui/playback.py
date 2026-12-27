"""Play and pause for scenes that move.

The motion runs from the start to the end and back again, forever. It is split
into frames, and each frame keeps its own image. The images sharpen a little
every time the motion comes around, instead of starting again.
"""

import time


class Playback:
    def __init__(self, frames, duration):
        self.frames = frames  # how many frames there are; 1 if nothing moves
        self.duration = duration  # seconds from the start to the end
        self.playing = False
        self._position = 0.0  # 0 to 1 is on the way out, 1 to 2 on the way back
        self._last = 0.0

    @property
    def frame(self):
        along = self._position if self._position <= 1 else 2 - self._position
        return round(along * (self.frames - 1))

    def toggle(self):
        self.playing = not self.playing and self.frames > 1
        self._last = time.monotonic()

    def go_to(self, frame):
        """Jump to a frame and pause there."""
        self.playing = False
        self._position = frame / max(self.frames - 1, 1)

    def advance(self):
        """Move on by the time that has passed since the last call."""
        now = time.monotonic()
        if self.playing:
            self._position = (self._position + (now - self._last) / self.duration) % 2
        self._last = now
