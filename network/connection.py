import socket
import ssl
import threading
from typing import Optional, Tuple

from network.framing import recv_frame, send_frame
from protocol.messages import Message
from protocol.serializer import deserialize_message, serialize_message


class MessageConnection:
    """
    Thread-safe wrapper around a socket for sending and receiving protocol messages.
    """

    def __init__(self, sock: socket.socket):
        self.sock = sock
        self._send_lock = threading.Lock()
        self._closed = False

    def send(self, message: Message) -> None:
        """
        Serialize and send a protocol message.
        """
        if self._closed:
            raise ConnectionError("Connection is closed")

        raw = serialize_message(message)

        with self._send_lock:
            send_frame(self.sock, raw)

    def receive(self) -> Message:
        """
        Receive and deserialize a protocol message.
        """
        if self._closed:
            raise ConnectionError("Connection is closed")

        raw = recv_frame(self.sock)
        return deserialize_message(raw)

    def close(self) -> None:
        """
        Close the underlying socket.
        """
        self._closed = True

        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass

        try:
            self.sock.close()
        except OSError:
            pass


def create_server_socket(
    host: str,
    port: int,
    backlog: int = 1,
) -> socket.socket:
    """
    Create, bind, and listen on a TCP server socket.
    """
    server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    server_sock.bind((host, port))
    server_sock.listen(backlog)

    return server_sock


def accept_client(
    server_sock: socket.socket,
    timeout: Optional[float] = None,
) -> Tuple[socket.socket, Tuple[str, int]]:
    """
    Accept a client connection from a listening server socket.
    """
    server_sock.settimeout(timeout)
    client_sock, address = server_sock.accept()
    return client_sock, address


def create_client_socket(
    host: str,
    port: int,
    timeout: Optional[float] = None,
) -> socket.socket:
    """
    Create and connect a TCP client socket.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    sock.connect((host, port))
    return sock


def wrap_server_tls(
    sock: socket.socket,
    cert_file: str,
    key_file: str,
) -> ssl.SSLSocket:
    """
    Wrap an accepted server-side socket with TLS.

    The host needs a certificate file and private key file.
    """
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=cert_file, keyfile=key_file)

    return context.wrap_socket(sock, server_side=True)


def wrap_client_tls(
    sock: socket.socket,
    server_hostname: Optional[str] = None,
    ca_file: Optional[str] = None,
    verify: bool = True,
) -> ssl.SSLSocket:
    """
    Wrap a client-side socket with TLS.

    If verify is False, traffic is still encrypted, but the client does not verify
    the server certificate identity. Verification should be enabled for real use.
    """
    if verify:
        context = ssl.create_default_context(cafile=ca_file)
    else:
        context = ssl._create_unverified_context()

    return context.wrap_socket(sock, server_hostname=server_hostname)