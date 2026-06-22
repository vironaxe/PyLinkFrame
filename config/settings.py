from dataclasses import dataclass


@dataclass
class Settings:
    """
    Application-wide configuration.

    For a real deployment, avoid hardcoding secrets directly in source files.
    Use environment variables, a local config file, or a secure secret manager.
    """

    # Network settings
    host: str = "0.0.0.0"
    port: int = 5000

    # Client connection target
    connect_host: str = "127.0.0.1"

    # Authentication
    # Change this before using the application.
    auth_token: str = "change-this-token"

    # Screen streaming
    target_fps: int = 15
    jpeg_quality: int = 60

    # Networking behavior
    socket_timeout_seconds: float = 10.0
    reconnect_delay_seconds: float = 3.0
    heartbeat_interval_seconds: float = 5.0

    # UI settings
    viewer_title: str = "Python Remote Desktop Viewer"
    viewer_width: int = 1024
    viewer_height: int = 768

    # Safety setting:
    # The host prints a visible console message when a client connects.
    show_connection_notice: bool = True


DEFAULT_SETTINGS = Settings()