import queue
import tkinter as tk
from typing import Callable, Optional

from PIL import Image, ImageTk

from capture.encoder import resize_to_fit
from input.local_events import (
    DisplayTransform,
    tk_key_to_protocol,
    tk_mouse_button_to_protocol,
    tk_scroll_delta_to_protocol,
)
from protocol import constants, messages
from protocol.messages import Message


class ViewerWindow:
    """
    Tkinter-based client viewer window.

    It displays the latest remote desktop frame and captures local keyboard
    and mouse events, converting them into protocol messages.
    """

    def __init__(
        self,
        title: str,
        width: int,
        height: int,
        on_input_message: Callable[[Message], None],
    ):
        self.root = tk.Tk()
        self.root.title(title)
        self.root.geometry(f"{width}x{height}")

        self.on_input_message = on_input_message

        self.label = tk.Label(self.root, bg="black")
        self.label.pack(fill=tk.BOTH, expand=True)

        self._frame_queue: "queue.Queue[tuple[Image.Image, int, int]]" = queue.Queue(maxsize=1)

        self._last_remote_image: Optional[Image.Image] = None
        self._last_remote_width: int = 0
        self._last_remote_height: int = 0

        self._display_width: int = 0
        self._display_height: int = 0

        self._photo_image = None

        self._bind_events()

        self.root.after(15, self._poll_frames)

    def _bind_events(self) -> None:
        """
        Bind keyboard, mouse, scroll, resize, and focus events.
        """
        self.root.bind("<Configure>", self._on_resize)

        self.label.bind("<Motion>", self._on_mouse_move)
        self.label.bind("<ButtonPress>", self._on_mouse_button_down)
        self.label.bind("<ButtonRelease>", self._on_mouse_button_up)

        self.label.bind("<MouseWheel>", self._on_mouse_scroll)

        # Linux scroll events
        self.label.bind("<Button-4>", self._on_linux_scroll_up)
        self.label.bind("<Button-5>", self._on_linux_scroll_down)

        self.root.bind("<KeyPress>", self._on_key_down)
        self.root.bind("<KeyRelease>", self._on_key_up)

        self.label.focus_set()
        self.label.bind("<Enter>", lambda event: self.label.focus_set())

    def submit_frame(self, image: Image.Image, remote_width: int, remote_height: int) -> None:
        """
        Thread-safe-ish frame submission.

        The networking thread may call this. The UI thread will pull only the
        newest frame from the queue.
        """
        try:
            while True:
                self._frame_queue.get_nowait()
        except queue.Empty:
            pass

        try:
            self._frame_queue.put_nowait((image, remote_width, remote_height))
        except queue.Full:
            pass

    def run(self) -> None:
        """
        Start the Tkinter event loop.
        """
        self.root.mainloop()

    def close(self) -> None:
        """
        Close the viewer window.
        """
        self.root.quit()
        self.root.destroy()

    def _poll_frames(self) -> None:
        """
        Periodically pull the newest received frame and render it.
        """
        try:
            image, remote_width, remote_height = self._frame_queue.get_nowait()
            self._last_remote_image = image
            self._last_remote_width = remote_width
            self._last_remote_height = remote_height
            self._render_latest_frame()
        except queue.Empty:
            pass

        self.root.after(15, self._poll_frames)

    def _render_latest_frame(self) -> None:
        """
        Render the latest remote image resized to fit the current window.
        """
        if self._last_remote_image is None:
            return

        window_width = max(1, self.label.winfo_width())
        window_height = max(1, self.label.winfo_height())

        resized, _scale = resize_to_fit(
            self._last_remote_image,
            window_width,
            window_height,
        )

        self._display_width, self._display_height = resized.size

        self._photo_image = ImageTk.PhotoImage(resized)
        self.label.configure(image=self._photo_image)

    def _on_resize(self, event) -> None:
        self._render_latest_frame()

    def _get_transform(self) -> Optional[DisplayTransform]:
        if (
            self._last_remote_width <= 0
            or self._last_remote_height <= 0
            or self._display_width <= 0
            or self._display_height <= 0
        ):
            return None

        return DisplayTransform(
            display_width=self._display_width,
            display_height=self._display_height,
            remote_width=self._last_remote_width,
            remote_height=self._last_remote_height,
        )

    def _event_to_remote_xy(self, event) -> Optional[tuple[int, int]]:
        transform = self._get_transform()

        if transform is None:
            return None

        return transform.to_remote(event.x, event.y)

    def _safe_send(self, message: Message) -> None:
        try:
            self.on_input_message(message)
        except Exception:
            # Avoid crashing the UI if the connection closes.
            pass

    def _on_mouse_move(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        self._safe_send(messages.mouse_move(x, y))

    def _on_mouse_button_down(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        button = tk_mouse_button_to_protocol(event.num)

        self._safe_send(
            messages.mouse_button(
                button=button,
                action=constants.BUTTON_DOWN,
                x=x,
                y=y,
            )
        )

    def _on_mouse_button_up(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        button = tk_mouse_button_to_protocol(event.num)

        self._safe_send(
            messages.mouse_button(
                button=button,
                action=constants.BUTTON_UP,
                x=x,
                y=y,
            )
        )

    def _on_mouse_scroll(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        delta = tk_scroll_delta_to_protocol(event.delta)

        self._safe_send(messages.mouse_scroll(delta, x, y))

    def _on_linux_scroll_up(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        self._safe_send(messages.mouse_scroll(1, x, y))

    def _on_linux_scroll_down(self, event) -> None:
        point = self._event_to_remote_xy(event)

        if point is None:
            return

        x, y = point
        self._safe_send(messages.mouse_scroll(-1, x, y))

    def _on_key_down(self, event) -> None:
        key = tk_key_to_protocol(event.keysym, event.char)

        if not key:
            return

        self._safe_send(messages.key_event(key, constants.KEY_DOWN))

    def _on_key_up(self, event) -> None:
        key = tk_key_to_protocol(event.keysym, event.char)

        if not key:
            return

        self._safe_send(messages.key_event(key, constants.KEY_UP))