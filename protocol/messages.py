from dataclasses import dataclass
from typing import Any, Dict, Optional

from protocol import constants


@dataclass
class Message:
    """
    Generic protocol message.

    type:
        A string identifying the message type.

    payload:
        A dictionary containing message-specific data.
    """

    type: str
    payload: Dict[str, Any]


def auth_request(token_hash: str) -> Message:
    return Message(
        type=constants.MSG_AUTH_REQUEST,
        payload={
            "token_hash": token_hash,
        },
    )


def auth_response(status: str, reason: Optional[str] = None) -> Message:
    payload = {
        "status": status,
    }

    if reason:
        payload["reason"] = reason

    return Message(
        type=constants.MSG_AUTH_RESPONSE,
        payload=payload,
    )


def frame_message(
    image_bytes: bytes,
    width: int,
    height: int,
    encoding: str = "jpeg",
) -> Message:
    return Message(
        type=constants.MSG_FRAME,
        payload={
            "encoding": encoding,
            "width": width,
            "height": height,
            "image": image_bytes,
        },
    )


def mouse_move(x: int, y: int) -> Message:
    return Message(
        type=constants.MSG_MOUSE_MOVE,
        payload={
            "x": x,
            "y": y,
        },
    )


def mouse_button(button: str, action: str, x: int, y: int) -> Message:
    return Message(
        type=constants.MSG_MOUSE_BUTTON,
        payload={
            "button": button,
            "action": action,
            "x": x,
            "y": y,
        },
    )


def mouse_scroll(delta: int, x: int, y: int) -> Message:
    return Message(
        type=constants.MSG_MOUSE_SCROLL,
        payload={
            "delta": delta,
            "x": x,
            "y": y,
        },
    )


def key_event(key: str, action: str) -> Message:
    return Message(
        type=constants.MSG_KEY,
        payload={
            "key": key,
            "action": action,
        },
    )


def ping() -> Message:
    return Message(
        type=constants.MSG_PING,
        payload={},
    )


def pong() -> Message:
    return Message(
        type=constants.MSG_PONG,
        payload={},
    )


def error(reason: str) -> Message:
    return Message(
        type=constants.MSG_ERROR,
        payload={
            "reason": reason,
        },
    )


def close(reason: Optional[str] = None) -> Message:
    payload = {}

    if reason:
        payload["reason"] = reason

    return Message(
        type=constants.MSG_CLOSE,
        payload=payload,
    )