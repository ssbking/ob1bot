#!/usr/bin/env python3
import json
import logging
import re
import socket
import struct
import sys
from pathlib import Path
from typing import BinaryIO

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.ipc.protocol import MAX_PAYLOAD_BYTES, PROTOCOL_VERSION
from personal_agent.ipc.server import resolve_socket_path


MAX_CHROME_RESPONSE_BYTES = 1024 * 1024
ORIGIN_PATTERN = re.compile(r"chrome-extension://[a-p]{32}/\Z")


def configure_logger() -> logging.Logger:
    logger = logging.getLogger("pda_native_host")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    logger.addHandler(handler)
    return logger


def read_exact(stream: BinaryIO, length: int) -> bytes | None:
    chunks = bytearray()
    while len(chunks) < length:
        chunk = stream.read(length - len(chunks))
        if not chunk:
            if not chunks:
                return None
            raise EOFError("Incomplete native messaging frame")
        chunks.extend(chunk)
    return bytes(chunks)


def write_frame(stream: BinaryIO, payload: bytes) -> None:
    stream.write(struct.pack("=I", len(payload)))
    stream.write(payload)
    stream.flush()


def error_response(message: str) -> bytes:
    return json.dumps(
        {
            "version": PROTOCOL_VERSION,
            "ok": False,
            "error": message,
        },
        separators=(",", ":"),
    ).encode("utf-8")


def run(
    input_stream: BinaryIO,
    output_stream: BinaryIO,
    socket_path: str | Path | None = None,
) -> int:
    logger = configure_logger()
    daemon_socket: socket.socket | None = None
    daemon_stream = None
    path = Path(socket_path) if socket_path is not None else resolve_socket_path()

    try:
        while True:
            header = read_exact(input_stream, 4)
            if header is None:
                return 0
            message_length = struct.unpack("=I", header)[0]
            if message_length > MAX_PAYLOAD_BYTES:
                write_frame(output_stream, error_response("Message exceeds 256 KiB."))
                logger.warning("rejected oversized browser frame length=%d", message_length)
                return 1

            payload = read_exact(input_stream, message_length)
            if payload is None:
                raise EOFError("Incomplete native messaging payload")

            try:
                request = json.loads(payload.decode("utf-8"))
                if not isinstance(request, dict):
                    raise ValueError("Expected a JSON object")
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                write_frame(output_stream, error_response("Message must be UTF-8 JSON."))
                logger.warning("rejected malformed browser message")
                continue

            try:
                if daemon_socket is None:
                    daemon_socket = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                    daemon_socket.settimeout(15)
                    daemon_socket.connect(str(path))
                    daemon_stream = daemon_socket.makefile("rwb")

                daemon_stream.write(payload + b"\n")
                daemon_stream.flush()
                response = daemon_stream.readline(MAX_PAYLOAD_BYTES + 1)
                if not response or not response.endswith(b"\n") or len(response) > MAX_PAYLOAD_BYTES:
                    raise OSError("Invalid or oversized daemon response")
                response_payload = response[:-1]
                if len(response_payload) > MAX_CHROME_RESPONSE_BYTES:
                    raise OSError("Daemon response exceeds Chrome host limit")
                write_frame(output_stream, response_payload)
            except (OSError, TimeoutError) as exc:
                logger.error("daemon connection failed error_type=%s", type(exc).__name__)
                if daemon_stream is not None:
                    daemon_stream.close()
                    daemon_stream = None
                if daemon_socket is not None:
                    daemon_socket.close()
                    daemon_socket = None
                write_frame(output_stream, error_response("Local agent is unavailable."))
    except EOFError:
        logger.warning("received incomplete native messaging frame")
        return 1
    finally:
        if daemon_stream is not None:
            daemon_stream.close()
        if daemon_socket is not None:
            daemon_socket.close()


def main() -> int:
    if len(sys.argv) < 2 or not ORIGIN_PATTERN.fullmatch(sys.argv[1]):
        configure_logger()
        logging.getLogger("pda_native_host").error(
            "missing or invalid Chrome extension origin"
        )
        return 1
    return run(sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    raise SystemExit(main())
