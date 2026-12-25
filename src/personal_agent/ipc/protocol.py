import json
from typing import Any


PROTOCOL_VERSION = 1
MAX_PAYLOAD_BYTES = 256 * 1024
MESSAGE_TYPES = frozenset(
    {
        "profile.register",
        "profile.status",
        "capture.create",
        "task.submit",
        "task.cancel",
        "task.list",
        "approval.respond",
        "handoff.prepare",
        "workflow.resume",
    }
)


class ProtocolError(ValueError):
    pass


def decode_request(payload: bytes) -> dict[str, Any]:
    if len(payload) > MAX_PAYLOAD_BYTES:
        raise ProtocolError("Request exceeds the 256 KiB limit")
    try:
        text = payload.decode("utf-8")
        request = json.loads(text, object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProtocolError("Request must be valid UTF-8 JSON") from exc

    if not isinstance(request, dict):
        raise ProtocolError("Request must be a JSON object")
    if type(request.get("version")) is not int or request["version"] != PROTOCOL_VERSION:
        raise ProtocolError("Unsupported protocol version")
    message_type = request.get("type")
    if not isinstance(message_type, str) or message_type not in MESSAGE_TYPES:
        raise ProtocolError("Unsupported message type")
    return request


def encode_response(message_type: str, result: dict[str, Any]) -> bytes:
    return (
        json.dumps(
            {
                "version": PROTOCOL_VERSION,
                "ok": True,
                "type": message_type,
                "result": result,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )


def encode_error(message_type: str | None, error: str) -> bytes:
    return (
        json.dumps(
            {
                "version": PROTOCOL_VERSION,
                "ok": False,
                "type": message_type,
                "error": error,
            },
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("Duplicate JSON fields are not allowed")
        result[key] = value
    return result
