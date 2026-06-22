import socket
import struct
from typing import Optional


_HEADER_SIZE = 4
_MAX_MESSAGE_SIZE = 50 * 1024 * 1024  # 50 MB safety limit


class ConnectionClosedError(ConnectionError):
    """
    Raised when the peer closes the connection.
    """


def _recv_exact(sock: socket.socket, size: int) -> bytes:
    """
    Receive exactly `size` bytes from a socket.

    Raises:
        ConnectionClosedError:
            If the peer closes the connection before enough bytes are received.
    """
    chunks = []
    remaining = size

    while remaining > 0:
        chunk = sock.recv(remaining)

        if not chunk:
            raise ConnectionClosedError("Connection closed by peer")

        chunks.append(chunk)
        remaining -= len(chunk)

    return b"".join(chunks)


def send_frame(sock: socket.socket, payload: bytes) -> None:
    """
    Send a single length-prefixed binary frame.

    Frame format:

        4-byte unsigned big-endian length
        followed by payload bytes
    """
    if not isinstance(payload, bytes):
        raise TypeError("payload must be bytes")

    if len(payload) > _MAX_MESSAGE_SIZE:
        raise ValueError("Message is too large")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def recv_frame(sock: socket.socket) -> bytes:
    """
    Receive a single length-prefixed binary frame.
    """
    header = _recv_exact(sock, _HEADER_SIZE)
    length = struct.unpack("!I", header)[0]

    if length > _MAX_MESSAGE_SIZE:
        raise ValueError("Incoming message is too large")

    if length == 0:
        return b""

    return _recv_exact(sock, length)


def try_recv_frame(sock: socket.socket) -> Optional[bytes]:
    """
    Attempt to receive a frame.

    Returns:
        bytes:
            The received payload.

        None:
            If the socket times out.
    """
    try:
        return recv_frame(sock)
    except socket.timeout:
        return None