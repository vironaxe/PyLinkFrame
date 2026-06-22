import base64
import json
from typing import Any, Dict

from protocol.messages import Message


_BYTES_MARKER = "__bytes_base64__"


def _encode_value(value: Any) -> Any:
    """
    Convert Python values into JSON-safe values.

    Bytes are encoded as base64 so image frames can be sent inside
    normal protocol messages.
    """
    if isinstance(value, bytes):
        return {
            _BYTES_MARKER: base64.b64encode(value).decode("ascii")
        }

    if isinstance(value, dict):
        return {
            key: _encode_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [_encode_value(item) for item in value]

    return value


def _decode_value(value: Any) -> Any:
    """
    Convert JSON-safe values back into Python values.
    """
    if isinstance(value, dict):
        if _BYTES_MARKER in value:
            return base64.b64decode(value[_BYTES_MARKER].encode("ascii"))

        return {
            key: _decode_value(item)
            for key, item in value.items()
        }

    if isinstance(value, list):
        return [_decode_value(item) for item in value]

    return value


def message_to_dict(message: Message) -> Dict[str, Any]:
    return {
        "type": message.type,
        "payload": _encode_value(message.payload),
    }


def dict_to_message(data: Dict[str, Any]) -> Message:
    if "type" not in data:
        raise ValueError("Protocol message is missing 'type'")

    if "payload" not in data:
        raise ValueError("Protocol message is missing 'payload'")

    if not isinstance(data["payload"], dict):
        raise ValueError("Protocol message payload must be a dictionary")

    return Message(
        type=data["type"],
        payload=_decode_value(data["payload"]),
    )


def serialize_message(message: Message) -> bytes:
    """
    Serialize a Message object into UTF-8 JSON bytes.
    """
    data = message_to_dict(message)
    return json.dumps(data, separators=(",", ":")).encode("utf-8")


def deserialize_message(raw: bytes) -> Message:
    """
    Deserialize UTF-8 JSON bytes into a Message object.
    """
    data = json.loads(raw.decode("utf-8"))

    if not isinstance(data, dict):
        raise ValueError("Protocol message must decode to a dictionary")

    return dict_to_message(data)