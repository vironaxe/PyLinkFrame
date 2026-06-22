from dataclasses import dataclass
from typing import Optional

import mss
from PIL import Image


@dataclass
class CapturedFrame:
    """
    Represents one captured desktop frame.
    """

    image: Image.Image
    width: int
    height: int


class ScreenCapturer:
    """
    Captures the primary desktop monitor.

    This class currently captures the first monitor returned by mss.
    Multi-monitor selection can be added later.
    """

    def __init__(self, monitor_index: int = 1):
        self.monitor_index = monitor_index
        self._sct: Optional[mss.mss] = None

    def __enter__(self):
        self._sct = mss.mss()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if self._sct is not None:
            self._sct.close()
            self._sct = None

    def capture(self) -> CapturedFrame:
        """
        Capture the current desktop frame.

        Returns:
            CapturedFrame containing a PIL RGB image.
        """
        if self._sct is None:
            self._sct = mss.mss()

        monitor = self._sct.monitors[self.monitor_index]
        raw = self._sct.grab(monitor)

        image = Image.frombytes(
            "RGB",
            raw.size,
            raw.rgb,
        )

        return CapturedFrame(
            image=image,
            width=image.width,
            height=image.height,
        )