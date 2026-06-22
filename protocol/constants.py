"""
Protocol constants.

The application sends framed messages over the network.
Each message has a type and a payload.
"""

# Message types
MSG_AUTH_REQUEST = "auth_request"
MSG_AUTH_RESPONSE = "auth_response"

MSG_FRAME = "frame"

MSG_MOUSE_MOVE = "mouse_move"
MSG_MOUSE_BUTTON = "mouse_button"
MSG_MOUSE_SCROLL = "mouse_scroll"

MSG_KEY = "key"

MSG_PING = "ping"
MSG_PONG = "pong"

MSG_ERROR = "error"
MSG_CLOSE = "close"


# Authentication status values
AUTH_OK = "ok"
AUTH_FAILED = "failed"


# Mouse button names
MOUSE_LEFT = "left"
MOUSE_RIGHT = "right"
MOUSE_MIDDLE = "middle"


# Mouse button actions
BUTTON_DOWN = "down"
BUTTON_UP = "up"


# Keyboard actions
KEY_DOWN = "down"
KEY_UP = "up"