import argparse
import logging
import threading
import time

from capture.encoder import decode_jpeg
from config.settings import DEFAULT_SETTINGS
from network.auth import client_authenticate
from network.connection import (
    MessageConnection,
    create_client_socket,
    wrap_client_tls,
)
from network.framing import ConnectionClosedError
from protocol import constants, messages
from protocol.messages import Message
from ui.viewer_window import ViewerWindow
from utils.logging import setup_logging, get_logger


logger = get_logger(__name__)


class RemoteDesktopClient:
    """
    Client/viewer side of the remote desktop application.

    Responsibilities:
        - Connect to the host.
        - Authenticate.
        - Receive and display remote desktop frames.
        - Capture local input from the viewer window and forward it to the host.
    """

    def __init__(
        self,
        host: str,
        port: int,
        auth_token: str,
        use_tls: bool = False,
        tls_verify: bool = False,
        tls_ca_file: str | None = None,
        reconnect_delay_seconds: float = 3.0,
    ):
        self.host = host
        self.port = port
        self.auth_token = auth_token
        self.use_tls = use_tls
        self.tls_verify = tls_verify
        self.tls_ca_file = tls_ca_file
        self.reconnect_delay_seconds = reconnect_delay_seconds

        self.connection: MessageConnection | None = None
        self.viewer: ViewerWindow | None = None

        self._stop_event = threading.Event()
        self._connection_lock = threading.Lock()

    def connect(self) -> bool:
        """
        Connect and authenticate with the remote host.
        """
        try:
            logger.info("Connecting to %s:%s", self.host, self.port)

            raw_sock = create_client_socket(
                self.host,
                self.port,
                timeout=DEFAULT_SETTINGS.socket_timeout_seconds,
            )

            if self.use_tls:
                logger.info("Wrapping connection with TLS")

                sock = wrap_client_tls(
                    raw_sock,
                    server_hostname=self.host if self.tls_verify else None,
                    ca_file=self.tls_ca_file,
                    verify=self.tls_verify,
                )
            else:
                logger.warning(
                    "TLS is disabled. Connection is not encrypted. "
                    "Use --tls to enable encrypted transport."
                )
                sock = raw_sock

            authenticated = client_authenticate(sock, self.auth_token)

            if not authenticated:
                logger.error("Authentication failed")
                sock.close()
                return False

            logger.info("Authenticated successfully")

            with self._connection_lock:
                self.connection = MessageConnection(sock)

            return True

        except Exception as exc:
            logger.error("Connection failed: %s", exc)
            return False

    def run(self) -> None:
        """
        Start the client UI and background receiver thread.
        """
        if not self.connect():
            logger.error("Unable to establish initial connection")
            return

        self.viewer = ViewerWindow(
            title=DEFAULT_SETTINGS.viewer_title,
            width=DEFAULT_SETTINGS.viewer_width,
            height=DEFAULT_SETTINGS.viewer_height,
            on_input_message=self.send_input_message,
        )

        receiver_thread = threading.Thread(
            target=self._receiver_loop,
            daemon=True,
        )
        receiver_thread.start()

        heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop,
            daemon=True,
        )
        heartbeat_thread.start()

        try:
            self.viewer.run()
        finally:
            self.stop()

    def stop(self) -> None:
        """
        Stop the client and close the active connection.
        """
        self._stop_event.set()

        with self._connection_lock:
            if self.connection is not None:
                try:
                    self.connection.send(messages.close("Client closed"))
                except Exception:
                    pass

                self.connection.close()
                self.connection = None

    def send_input_message(self, message: Message) -> None:
        """
        Send a keyboard or mouse message to the host.
        """
        with self._connection_lock:
            connection = self.connection

        if connection is None:
            return

        try:
            connection.send(message)
        except Exception as exc:
            logger.debug("Failed to send input message: %s", exc)

    def _receiver_loop(self) -> None:
        """
        Receive frame messages from the host and submit them to the viewer.
        """
        while not self._stop_event.is_set():
            with self._connection_lock:
                connection = self.connection

            if connection is None:
                time.sleep(0.1)
                continue

            try:
                message = connection.receive()

                if message.type == constants.MSG_FRAME:
                    self._handle_frame(message)

                elif message.type == constants.MSG_PONG:
                    logger.debug("Received pong")

                elif message.type == constants.MSG_CLOSE:
                    logger.info("Host closed the session")
                    break

                elif message.type == constants.MSG_ERROR:
                    logger.error("Host error: %s", message.payload.get("reason"))

                else:
                    logger.debug("Ignoring unsupported message type: %s", message.type)

            except (ConnectionError, ConnectionClosedError, OSError) as exc:
                logger.warning("Receiver connection lost: %s", exc)
                break

            except Exception as exc:
                logger.exception("Receiver error: %s", exc)
                break

        self._stop_event.set()

        if self.viewer is not None:
            try:
                self.viewer.root.after(0, self.viewer.close)
            except Exception:
                pass

    def _heartbeat_loop(self) -> None:
        """
        Periodically send ping messages to help detect broken connections.
        """
        while not self._stop_event.is_set():
            time.sleep(DEFAULT_SETTINGS.heartbeat_interval_seconds)

            with self._connection_lock:
                connection = self.connection

            if connection is None:
                continue

            try:
                connection.send(messages.ping())
            except Exception as exc:
                logger.debug("Heartbeat failed: %s", exc)
                self._stop_event.set()
                break

    def _handle_frame(self, message: Message) -> None:
        """
        Decode a JPEG frame and submit it to the viewer.
        """
        if self.viewer is None:
            return

        payload = message.payload

        if payload.get("encoding") != "jpeg":
            logger.warning("Unsupported frame encoding: %s", payload.get("encoding"))
            return

        image_bytes = payload["image"]
        width = int(payload["width"])
        height = int(payload["height"])

        image = decode_jpeg(image_bytes)

        self.viewer.submit_frame(
            image=image,
            remote_width=width,
            remote_height=height,
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Python Remote Desktop Client")

    parser.add_argument("--host", default=DEFAULT_SETTINGS.connect_host)
    parser.add_argument("--port", type=int, default=DEFAULT_SETTINGS.port)
    parser.add_argument("--token", default=DEFAULT_SETTINGS.auth_token)

    parser.add_argument(
        "--tls",
        action="store_true",
        help="Use TLS encryption",
    )

    parser.add_argument(
        "--tls-verify",
        action="store_true",
        help="Verify server TLS certificate",
    )

    parser.add_argument(
        "--tls-ca-file",
        default=None,
        help="CA file used when verifying the server certificate",
    )

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    setup_logging(logging.DEBUG if args.debug else logging.INFO)

    client = RemoteDesktopClient(
        host=args.host,
        port=args.port,
        auth_token=args.token,
        use_tls=args.tls,
        tls_verify=args.tls_verify,
        tls_ca_file=args.tls_ca_file,
        reconnect_delay_seconds=DEFAULT_SETTINGS.reconnect_delay_seconds,
    )

    try:
        client.run()
    except KeyboardInterrupt:
        logger.info("Client stopped by user")
        client.stop()


if __name__ == "__main__":
    main()