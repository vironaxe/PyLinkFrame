import pyautogui

from protocol import constants


class RemoteInputInjector:
    """
    Injects received keyboard and mouse events into the host operating system.

    This should only be enabled on machines where the user has explicit
    authorization to allow remote control.
    """

    def __init__(self):
        # PyAutoGUI failsafe:
        # Moving the mouse to the top-left corner can interrupt automation.
        pyautogui.FAILSAFE = True

    def move_mouse(self, x: int, y: int) -> None:
        """
        Move the host mouse pointer to absolute screen coordinates.
        """
        pyautogui.moveTo(x, y)

    def mouse_button(self, button: str, action: str, x: int, y: int) -> None:
        """
        Press or release a mouse button at absolute screen coordinates.
        """
        pyautogui.moveTo(x, y)

        if action == constants.BUTTON_DOWN:
            pyautogui.mouseDown(button=button)
        elif action == constants.BUTTON_UP:
            pyautogui.mouseUp(button=button)

    def mouse_scroll(self, delta: int, x: int, y: int) -> None:
        """
        Scroll the mouse wheel at absolute screen coordinates.
        """
        pyautogui.moveTo(x, y)
        pyautogui.scroll(delta)

    def key_event(self, key: str, action: str) -> None:
        """
        Press or release a keyboard key.

        The key names must be compatible with pyautogui.
        """
        normalized_key = self._normalize_key(key)

        if not normalized_key:
            return

        if action == constants.KEY_DOWN:
            pyautogui.keyDown(normalized_key)
        elif action == constants.KEY_UP:
            pyautogui.keyUp(normalized_key)

    def _normalize_key(self, key: str) -> str:
        """
        Convert common UI key names into PyAutoGUI key names.
        """
        if not key:
            return ""

        mapping = {
            "Return": "enter",
            "BackSpace": "backspace",
            "Tab": "tab",
            "Escape": "esc",
            "space": "space",
            "Shift_L": "shift",
            "Shift_R": "shift",
            "Control_L": "ctrl",
            "Control_R": "ctrl",
            "Alt_L": "alt",
            "Alt_R": "alt",
            "Left": "left",
            "Right": "right",
            "Up": "up",
            "Down": "down",
            "Delete": "delete",
            "Home": "home",
            "End": "end",
            "Prior": "pageup",
            "Next": "pagedown",
        }

        if key in mapping:
            return mapping[key]

        if len(key) == 1:
            return key.lower()

        return key.lower()