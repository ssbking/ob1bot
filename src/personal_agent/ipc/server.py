import argparse
import logging
import os
import socket
import socketserver
import stat
import sys
import threading
import uuid
from pathlib import Path
from typing import Any, Mapping

from ..config import resolve_workspace
from ..core.capture import capture_text
from ..routing.policy import classify_privacy
from .protocol import (
    MAX_PAYLOAD_BYTES,
    ProtocolError,
    decode_request,
    encode_error,
    encode_response,
)


PROFILE_STORAGE_IDS = {"personal": "personal", "tiaash": "work-tiaash"}
MAX_TASK_DESCRIPTION = 4096
MAX_QUEUED_TASKS = 32
MAX_HANDOFF_TEXT = 32 * 1024


def resolve_socket_path(
    environ: Mapping[str, str] | None = None,
    uid: int | None = None,
) -> Path:
    values = os.environ if environ is None else environ
    user_id = os.getuid() if uid is None else uid
    runtime = values.get("XDG_RUNTIME_DIR")
    if runtime:
        runtime_path = Path(runtime).expanduser()
        try:
            info = runtime_path.stat()
            if (
                stat.S_ISDIR(info.st_mode)
                and info.st_uid == user_id
                and os.access(runtime_path, os.W_OK | os.X_OK)
            ):
                return runtime_path / "pda-agent" / "agent.sock"
        except OSError:
            pass
    return Path("/tmp") / f"pda-agent-{user_id}" / "agent.sock"


class AgentService:
    def __init__(self, workspace_root: str | Path | None = None):
        self.workspace_root = (
            Path(workspace_root).expanduser().resolve()
            if workspace_root is not None
            else resolve_workspace()
        )
        self._lock = threading.Lock()
        self._tasks: dict[str, dict[str, Any]] = {}
        self._approvals: dict[str, dict[str, Any]] = {}

    def dispatch(
        self,
        request: dict[str, Any],
        active_profile: str | None,
    ) -> tuple[dict[str, Any], str | None]:
        message_type = request["type"]
        allowed_fields = {
            "profile.register": {"version", "type", "profile"},
            "profile.status": {"version", "type"},
            "capture.create": {"version", "type", "text", "source"},
            "task.submit": {"version", "type", "description"},
            "task.cancel": {"version", "type", "task_id"},
            "task.list": {"version", "type"},
            "approval.respond": {"version", "type", "approval_id", "approved"},
            "handoff.prepare": {"version", "type", "text"},
            "workflow.resume": {"version", "type", "workflow_id"},
        }
        if set(request) - allowed_fields[message_type]:
            raise ProtocolError("Request contains unsupported fields")

        if message_type == "profile.register":
            profile = request.get("profile")
            if not isinstance(profile, str) or profile not in PROFILE_STORAGE_IDS:
                raise ProtocolError("Profile must be personal or tiaash")
            return {"profile": profile, "registered": True}, profile

        if active_profile not in PROFILE_STORAGE_IDS:
            raise ProtocolError("Register a profile before sending this request")

        if message_type == "profile.status":
            return {"profile": active_profile}, active_profile

        if message_type == "capture.create":
            text = _required_text(request, "text", MAX_PAYLOAD_BYTES)
            source = request.get("source", "ipc")
            if not isinstance(source, str) or not source or len(source) > 64:
                raise ProtocolError("Source must be a non-empty string of at most 64 characters")
            result = capture_text(
                self.workspace_root,
                text,
                PROFILE_STORAGE_IDS[active_profile],
                source,
            )
            return {
                "profile": active_profile,
                "capture_id": result.capture_id,
                "stored": True,
            }, active_profile

        if message_type == "task.submit":
            description = _required_text(request, "description", MAX_TASK_DESCRIPTION)
            task = {
                "task_id": str(uuid.uuid4()),
                "profile": active_profile,
                "description": description,
                "status": "queued",
            }
            with self._lock:
                queued = sum(
                    item["profile"] == active_profile and item["status"] == "queued"
                    for item in self._tasks.values()
                )
                if queued >= MAX_QUEUED_TASKS:
                    raise ProtocolError("The active profile task queue is full")
                self._tasks[task["task_id"]] = task
            return _public_task(task), active_profile

        if message_type == "task.cancel":
            task_id = _required_id(request, "task_id")
            with self._lock:
                task = self._tasks.get(task_id)
                if task is None or task["profile"] != active_profile:
                    raise ProtocolError("Task was not found in the active profile")
                if task["status"] != "queued":
                    raise ProtocolError("Only queued tasks can be cancelled")
                task["status"] = "cancelled"
                return _public_task(task), active_profile

        if message_type == "task.list":
            with self._lock:
                tasks = [
                    _public_task(task)
                    for task in self._tasks.values()
                    if task["profile"] == active_profile
                ][-MAX_QUEUED_TASKS:]
            return {"tasks": tasks}, active_profile

        if message_type == "approval.respond":
            approval_id = _required_id(request, "approval_id")
            approved = request.get("approved")
            if type(approved) is not bool:
                raise ProtocolError("approved must be a boolean")
            with self._lock:
                approval = self._approvals.get(approval_id)
                if approval is None or approval["profile"] != active_profile:
                    raise ProtocolError("Approval was not found in the active profile")
                if approval["approved"] is not None:
                    raise ProtocolError("Approval has already been answered")
                approval["approved"] = approved
            return {"approval_id": approval_id, "recorded": True}, active_profile

        if message_type == "handoff.prepare":
            text = _required_text(request, "text", MAX_HANDOFF_TEXT)
            classification = classify_privacy(text)
            if classification.privacy_class == "sensitive":
                raise ProtocolError("Sensitive content cannot be prepared for handoff")
            handoff_id = str(uuid.uuid4())
            approval_required = classification.privacy_class != "public"
            if approval_required:
                with self._lock:
                    self._approvals[handoff_id] = {
                        "profile": active_profile,
                        "approved": None,
                    }
            return {
                "handoff_id": handoff_id,
                "approval_id": handoff_id if approval_required else None,
                "profile": active_profile,
                "preview": text,
                "privacy_class": classification.privacy_class,
                "approval_required": approval_required,
                "manual_copy_only": True,
                "auto_submit": False,
            }, active_profile

        if message_type == "workflow.resume":
            workflow_id = _required_id(request, "workflow_id")
            return {
                "workflow_id": workflow_id,
                "status": "unavailable",
                "message": "No resumable workflow is configured; nothing was executed.",
            }, active_profile

        raise ProtocolError("Unsupported message type")


class _AgentRequestHandler(socketserver.StreamRequestHandler):
    def handle(self) -> None:
        self.active_profile: str | None = None
        while True:
            line = self.rfile.readline(MAX_PAYLOAD_BYTES + 2)
            if not line:
                return

            if len(line) > MAX_PAYLOAD_BYTES + 1 or not line.endswith(b"\n"):
                self.wfile.write(
                    encode_error(None, "Request exceeds the 256 KiB limit")
                )
                self.wfile.flush()
                return

            message_type: str | None = None
            try:
                payload = line[:-1]
                if len(payload) > MAX_PAYLOAD_BYTES:
                    raise ProtocolError("Request exceeds the 256 KiB limit")
                request = decode_request(payload)
                message_type = request["type"]
                result, self.active_profile = self.server.service.dispatch(  # type: ignore[attr-defined]
                    request,
                    self.active_profile,
                )
                response = encode_response(message_type, result)
                self.server.logger.info(  # type: ignore[attr-defined]
                    "request accepted type=%s profile=%s",
                    message_type,
                    self.active_profile or "unregistered",
                )
            except ProtocolError as exc:
                safe_error = str(exc)
                if len(safe_error) > 180:
                    safe_error = safe_error[:180]
                response = encode_error(message_type, safe_error)
                self.server.logger.warning(  # type: ignore[attr-defined]
                    "request rejected type=%s error_type=%s",
                    message_type or "invalid",
                    type(exc).__name__,
                )
            except OSError:
                response = encode_error(message_type, "Local operation failed; check daemon logs")
                self.server.logger.error(  # type: ignore[attr-defined]
                    "request failed type=%s error_type=OSError",
                    message_type or "invalid",
                )
            except ValueError as exc:
                response = encode_error(message_type, str(exc)[:180])
                self.server.logger.warning(  # type: ignore[attr-defined]
                    "request rejected type=%s error_type=%s",
                    message_type or "invalid",
                    type(exc).__name__,
                )

            self.wfile.write(response)
            self.wfile.flush()


class _ThreadedUnixServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    block_on_close = False


class AgentUnixServer(_ThreadedUnixServer):
    def __init__(
        self,
        socket_path: str | Path,
        service: AgentService | None = None,
        logger: logging.Logger | None = None,
    ):
        self.socket_path = Path(socket_path).expanduser()
        self.service = service or AgentService()
        self.logger = logger or logging.getLogger("personal_agent")
        self._prepare_socket_directory()
        self._remove_stale_socket()
        super().__init__(str(self.socket_path), _AgentRequestHandler)
        os.chmod(self.socket_path, 0o600)
        info = self.socket_path.lstat()
        self._socket_identity = (info.st_dev, info.st_ino)

    def _prepare_socket_directory(self) -> None:
        parent = self.socket_path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise OSError("Socket parent must be a real directory")
        if info.st_uid != os.getuid():
            raise PermissionError("Socket directory is not owned by this user")
        os.chmod(parent, 0o700)

    def _remove_stale_socket(self) -> None:
        try:
            info = self.socket_path.lstat()
        except FileNotFoundError:
            return
        if not stat.S_ISSOCK(info.st_mode) or info.st_uid != os.getuid():
            raise PermissionError("Refusing to replace a non-owned socket path")

        probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            probe.settimeout(0.2)
            probe.connect(str(self.socket_path))
        except (ConnectionRefusedError, FileNotFoundError):
            self.socket_path.unlink()
        else:
            raise OSError("Another pda-agentd is already listening")
        finally:
            probe.close()

    def server_close(self) -> None:
        super().server_close()
        try:
            info = self.socket_path.lstat()
        except FileNotFoundError:
            return
        if (info.st_dev, info.st_ino) == getattr(self, "_socket_identity", None):
            self.socket_path.unlink()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pda-agentd")
    parser.add_argument("--socket", help="Override the per-user socket path (for testing)")
    args = parser.parse_args(argv)

    from ..logging_setup import configure_rotating_logger

    logger = configure_rotating_logger()
    path = Path(args.socket).expanduser() if args.socket else resolve_socket_path()
    try:
        server = AgentUnixServer(path, logger=logger)
    except OSError as exc:
        print(f"pda-agentd: {exc}", file=sys.stderr)
        return 1

    logger.info("daemon started")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("daemon stopping")
    finally:
        server.server_close()
        logger.info("daemon stopped")
    return 0


def _required_text(request: dict[str, Any], field: str, maximum: int) -> str:
    value = request.get(field)
    if not isinstance(value, str) or not value.strip():
        raise ProtocolError(f"{field} must be a non-empty string")
    if len(value.encode("utf-8")) > maximum:
        raise ProtocolError(f"{field} exceeds the allowed size")
    return value


def _required_id(request: dict[str, Any], field: str) -> str:
    value = request.get(field)
    if not isinstance(value, str) or not value or len(value) > 128:
        raise ProtocolError(f"{field} must be a non-empty identifier")
    return value


def _public_task(task: dict[str, Any]) -> dict[str, Any]:
    return {
        "task_id": task["task_id"],
        "profile": task["profile"],
        "description": task["description"],
        "status": task["status"],
    }


if __name__ == "__main__":
    raise SystemExit(main())
