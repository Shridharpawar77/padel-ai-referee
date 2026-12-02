"""A ring buffer of decoded frames around the current position.

Seeking in H.264 decodes from the previous keyframe, so one random read can
take a second. The cache decodes a window of frames in one pass and keeps the
most recently used ones, so stepping back and forth is instant.
"""

from __future__ import annotations

from collections import OrderedDict
from typing import Callable, Iterable

import numpy as np

# (start, end) -> (frame index, BGR frame) for start <= index < end,
# e.g. lambda start, end: padel.io.video.iter_frames(video, start, end).
ReadRange = Callable[[int, int], Iterable[tuple[int, np.ndarray]]]

# A 1080p BGR frame is 6.2 MB, so 90 frames hold about 560 MB.
DEFAULT_CAPACITY = 90
DEFAULT_BEHIND = 30     # frames decoded before a missed frame (for stepping back)
DEFAULT_AHEAD = 45      # frames decoded from a missed frame onwards (for stepping or playing forward)


class FrameCache:
    """Frames by source index, decoded in windows and evicted least-recently-used first."""

    def __init__(self, read_range: ReadRange, capacity: int = DEFAULT_CAPACITY,
                 behind: int = DEFAULT_BEHIND, ahead: int = DEFAULT_AHEAD):
        if behind + ahead > capacity:
            raise ValueError("a decode window must fit in the cache")
        self.read_range = read_range
        self.capacity, self.behind, self.ahead = capacity, behind, ahead
        self.frames: OrderedDict[int, np.ndarray] = OrderedDict()
        self.decode_count = 0   # how many windows were decoded, for tests and the status bar

    def get(self, index: int) -> np.ndarray:
        """The BGR frame at a source index. Raises IndexError past the end of the video."""
        if index not in self.frames:
            self.decode_window(index)
        if index not in self.frames:
            raise IndexError(f"frame {index} is not in the video")
        self.frames.move_to_end(index)
        return self.frames[index]

    def decode_window(self, index: int) -> None:
        """Decode the frames around `index`.

        Moving forward (the previous frame is cached) decodes only ahead;
        a jump or a step back also decodes `behind` frames before it.
        """
        start = index if index - 1 in self.frames else max(0, index - self.behind)
        for frame_index, frame in self.read_range(start, index + self.ahead):
            self.frames[frame_index] = frame
            self.frames.move_to_end(frame_index)
        self.decode_count += 1
        while len(self.frames) > self.capacity:
            self.frames.popitem(last=False)
