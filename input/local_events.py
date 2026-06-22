from dataclasses import dataclass
from typing import Tuple

from protocol import constants


@dataclass
class DisplayTransform:
    """
    Maps coordinates from the client viewer window to the remote desktop.

    display_width/display_height:
        The size of the image currently displayed in the client window.

    remote_width/remote_height:
        The actual size of the remote desktop frame.
    """

    display_width: int
    display_height: int
    remote_width: int
    remote_height: int

    def to_remote(self, x: int, y: int) -> Tuple[int, int]:
        """
        Convert local displayed-image coordinates to remote desktop coordinates.
        """
        if self.display_width <= 0 or self.display_height <= 0:
            return 0, 0

        scale_x = self.remote_width / self.display_width
        scale_y = self.remote_height / self.display_height

        remote_x = int(x * scale_x)
        remote_y = int(y * scale_y)

        remote_x = max(0, min(remote_x, self.remote_width - 1))
        remote_y = max(0, min(remote_y, self.remote_height - 1))

        return remote_x, remote_y


def tk_mouse_button_to_protocol(button_number: int) -> str:
    """
    Convert Tkinter mouse button numbers to protocol button names.
    """
    if button_number == 1:
        return constants.MOUSE_LEFT

    if button_number == 2:
        return constants.MOUSE_MIDDLE

    if button_number == 3:
        return constants.MOUSE_RIGHT

    return constants.MOUSE_LEFT


def tk_scroll_delta_to_protocol(delta: int) -> int:
    """
    Normalize Tkinter mouse wheel delta.

    On Windows, Tkinter commonly reports multiples of 120.
    On other platforms, values may differ.
    """
    if delta == 0:
        return 0

    if abs(delta) >= 120:
        return int(delta / 120)

    return 1 if delta > 0 else -1


def tk_key_to_protocol(keysym: str, char: str = "") -> str:
    """
    Convert a Tkinter key event into a protocol key string.

    Printable characters are preferred when available.
    Special keys use Tkinter's keysym name and are normalized later by
    the host-side input injector.
    """
    if char and len(char) == 1 and char.isprintable():
        return char

    return keysym or ""