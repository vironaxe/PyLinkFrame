import argparse
import logging
import threading
import time

from capture.encoder import encode_jpeg
from capture.screen_capture import ScreenCapturer
from config.settings import DEFAULT_SETTINGS
from input.remote_injector import RemoteInputInjector
from network.auth import server_authenticate
from network.connection import (
    MessageConnection,
    accept_client,
    create_server_socket,
    wrap_server_tls,
)
from network.framing import ConnectionClosedError
from protocol import constants, messages
from utils.logging import setup_logging, get_logger


logger = get_logger(__name__)


class RemoteDesktopHost:
    """
    Host/server side of the remote desktop application.

    Responsibilities:
        - Listen for a client.
        - Authenticate the client.
        - Stream desktop frames.
        - Receive and inject keyboard/mouse input.
    """

    def __init__(
        self,
        host: str,
        port: int,
        auth_token: str,
        target_fps: int,
        jpeg_quality: int,
        tls_cert: str | None = None,
        tls_key: str | None = None,
        show_connection_notice: bool = True,
    ):
        self.host = host
        self.port = port
        self.auth_token = auth_token
        self.target_fps = target_fps
        self.jpeg_quality = jpeg_quality
        self.tls_cert = tls_cert
        self.tls_key = tls_key
        self.show_connection_notice = show_connection_notice

        self._stop_event = threading.Event()

    def run(self) -> None:
        """
        Start the host listener and serve one client at a time.
        """
        server_sock = create_server_socket(self.host, self.port)

        logger.info("Host listening on %s:%s", self.host, self.port)

        if not self.tls_cert or not self.tls_key:
            logger.warning(
                "TLS certificate/key not provided. Connection will not be encrypted. "
                "Use --tls-cert and --tls-key for encrypted transport."
            )

        try:
            while not self._stop_event.is_set():
                logger.info("Waiting for client connection...")

                raw_client_sock, address = accept_client(server_sock)
                logger.info("Client connected from %s:%s", address[0], address[1])

                if self.tls_cert and self.tls_key:
                    logger.info("Wrapping connection with TLS")
                    client_sock = wrap_server_tls(
                        raw_client_sock,
                        cert_file=self.tls_cert,
                        key_file=self.tls_key,
                    )
                else:
                    client_sock = raw_client_sock

                try:
                    authenticated = server_authenticate(client_sock, self.auth_token)

                    if not authenticated:
                        logger.warning("Client authentication failed")
                        client_sock.close()
                        continue

                    logger.info("Client authenticated successfully")

                    if self.show_connection_notice:
                        print()
                        print("===================================================")
                        print(" Remote desktop client connected and authenticated ")
                        print(f" Client address: {address[0]}:{address[1]}")
                        print("===================================================")
                        print()

                    connection = MessageConnection(client_sock)
                    self._serve_client(connection)

                except Exception as exc:
                    logger.exception("Client session ended with error: %s", exc)

                finally:
                    try:
                        client_sock.close()
                    except OSError:
                        pass

                    logger.info("Client disconnected")

        finally:
            server_sock.close()

    def stop(self) -> None:
        self._stop_event.set()

    def _serve_client(self, connection: MessageConnection) -> None:
        """
        Run sender and receiver loops for one authenticated client.
        """
        session_stop = threading.Event()

        sender_thread = threading.Thread(
            target=self._screen_sender_loop,
            args=(connection, session_stop),
            daemon=True,
        )

        receiver_thread = threading.Thread(
            target=self._input_receiver_loop,
            args=(connection, session_stop),
            daemon=True,
        )

        sender_thread.start()
        receiver_thread.start()

        while not session_stop.is_set():
            time.sleep(0.2)

        connection.close()

    def _screen_sender_loop(
        self,
        connection: MessageConnection,
        session_stop: threading.Event,
    ) -> None:
        """
        Continuously capture, encode, and send the desktop image.
        """
        frame_interval = 1.0 / max(1, self.target_fps)

        try:
            with ScreenCapturer() as capturer:
                while not session_stop.is_set():
                    start_time = time.time()

                    captured = capturer.capture()
                    image_bytes = encode_jpeg(
                        captured.image,
                        quality=self.jpeg_quality,
                    )

                    frame = messages.frame_message(
                        image_bytes=image_bytes,
                        width=captured.width,
                        height=captured.height,
                        encoding="jpeg",
                    )

                    connection.send(frame)

                    elapsed = time.time() - start_time
                    sleep_time = max(0.0, frame_interval - elapsed)

                    if sleep_time > 0:
                        time.sleep(sleep_time)

        except (ConnectionError, ConnectionClosedError, OSError) as exc:
            logger.info("Screen sender stopped: %s", exc)
        except Exception as exc:
            logger.exception("Screen sender error: %s", exc)
        finally:
            session_stop.set()

    def _input_receiver_loop(
        self,
        connection: MessageConnection,
        session_stop: threading.Event,
    ) -> None:
        """
        Receive control/input messages from the client and inject them locally.
        """
        injector = RemoteInputInjector()

        try:
            while not session_stop.is_set():
                message = connection.receive()

                if message.type == constants.MSG_MOUSE_MOVE:
                    injector.move_mouse(
                        int(message.payload["x"]),
                        int(message.payload["y"]),
                    )

                elif message.type == constants.MSG_MOUSE_BUTTON:
                    injector.mouse_button(
                        button=message.payload["button"],
                        action=message.payload["action"],
                        x=int(message.payload["x"]),
                        y=int(message.payload["y"]),
                    )

                elif message.type == constants.MSG_MOUSE_SCROLL:
                    injector.mouse_scroll(
                        delta=int(message.payload["delta"]),
                        x=int(message.payload["x"]),
                        y=int(message.payload["y"]),
                    )

                elif message.type == constants.MSG_KEY:
                    injector.key_event(
                        key=message.payload["key"],
                        action=message.payload["action"],
                    )

                elif message.type == constants.MSG_PING:
                    connection.send(messages.pong())

                elif message.type == constants.MSG_CLOSE:
                    logger.info("Client requested session close")
                    break

                else:
                    logger.debug("Ignoring unsupported message type: %s", message.type)

        except (ConnectionError, ConnectionClosedError, OSError) as exc:
            logger.info("Input receiver stopped: %s", exc)
        except Exception as exc:
            logger.exception("Input receiver error: %s", exc)
        finally:
            session_stop.set()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Python Remote Desktop Host")

    parser.add_argument("--host", default=DEFAULT_SETTINGS.host)
    parser.add_argument("--port", type=int, default=DEFAULT_SETTINGS.port)
    parser.add_argument("--token", default=DEFAULT_SETTINGS.auth_token)

    parser.add_argument("--fps", type=int, default=DEFAULT_SETTINGS.target_fps)
    parser.add_argument("--quality", type=int, default=DEFAULT_SETTINGS.jpeg_quality)

    parser.add_argument("--tls-cert", default=None)
    parser.add_argument("--tls-key", default=None)

    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable debug logging",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    setup_logging(logging.DEBUG if args.debug else logging.INFO)

    host = RemoteDesktopHost(
        host=args.host,
        port=args.port,
        auth_token=args.token,
        target_fps=args.fps,
        jpeg_quality=args.quality,
        tls_cert=args.tls_cert,
        tls_key=args.tls_key,
        show_connection_notice=DEFAULT_SETTINGS.show_connection_notice,
    )

    try:
        host.run()
    except KeyboardInterrupt:
        logger.info("Host stopped by user")
        host.stop()


if __name__ == "__main__":
    main()