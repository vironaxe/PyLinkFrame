import hashlib
import hmac

from protocol import constants
from protocol import messages
from protocol.serializer import deserialize_message, serialize_message
from network.framing import recv_frame, send_frame


def hash_token(token: str) -> str:
    """
    Create a SHA-256 hash of the authentication token.

    Note:
        This is simple shared-token authentication.
        For stronger production security, use TLS plus a challenge-response
        protocol or client certificates.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def client_authenticate(sock, token: str) -> bool:
    """
    Client-side authentication.

    Sends a hashed token to the host and waits for an auth response.
    """
    request = messages.auth_request(hash_token(token))
    send_frame(sock, serialize_message(request))

    raw_response = recv_frame(sock)
    response = deserialize_message(raw_response)

    if response.type != constants.MSG_AUTH_RESPONSE:
        return False

    return response.payload.get("status") == constants.AUTH_OK


def server_authenticate(sock, expected_token: str) -> bool:
    """
    Host-side authentication.

    Receives a hashed token from the client and compares it with
    the expected hash using constant-time comparison.
    """
    raw_request = recv_frame(sock)
    request = deserialize_message(raw_request)

    if request.type != constants.MSG_AUTH_REQUEST:
        response = messages.auth_response(
            constants.AUTH_FAILED,
            reason="Expected authentication request",
        )
        send_frame(sock, serialize_message(response))
        return False

    received_hash = request.payload.get("token_hash")
    expected_hash = hash_token(expected_token)

    if not isinstance(received_hash, str):
        response = messages.auth_response(
            constants.AUTH_FAILED,
            reason="Invalid authentication payload",
        )
        send_frame(sock, serialize_message(response))
        return False

    if not hmac.compare_digest(received_hash, expected_hash):
        response = messages.auth_response(
            constants.AUTH_FAILED,
            reason="Invalid token",
        )
        send_frame(sock, serialize_message(response))
        return False

    response = messages.auth_response(constants.AUTH_OK)
    send_frame(sock, serialize_message(response))
    return True