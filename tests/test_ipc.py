import json
import os
import socket
import sys
import tempfile
import threading
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.ipc.protocol import MAX_PAYLOAD_BYTES
from personal_agent.ipc.server import (
    AgentService,
    AgentUnixServer,
    resolve_socket_path,
)
from personal_agent.logging_setup import configure_rotating_logger
from personal_agent.storage.markdown_store import MarkdownStore


class IpcTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.socket_path = self.root / "runtime" / "pda-agent" / "agent.sock"
        self.server = AgentUnixServer(
            self.socket_path,
            service=AgentService(self.root / "workspace"),
        )
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.tempdir.cleanup()

    def connect(self) -> socket.socket:
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        connection.connect(str(self.socket_path))
        return connection

    def request(self, connection: socket.socket, message: dict) -> dict:
        stream = connection.makefile("rwb")
        stream.write(json.dumps(message, ensure_ascii=False).encode("utf-8") + b"\n")
        stream.flush()
        return json.loads(stream.readline())

    def register(self, connection: socket.socket, profile: str) -> dict:
        return self.request(
            connection,
            {"version": 1, "type": "profile.register", "profile": profile},
        )

    def test_socket_uses_private_directory_and_socket_modes(self) -> None:
        self.assertEqual(self.socket_path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(self.socket_path.stat().st_mode & 0o777, 0o600)

    def test_runtime_path_and_tmp_fallback(self) -> None:
        runtime = self.root / "xdg-runtime"
        runtime.mkdir(mode=0o700)
        self.assertEqual(
            resolve_socket_path(
                {"XDG_RUNTIME_DIR": str(runtime)},
                os.getuid(),
            ),
            runtime / "pda-agent" / "agent.sock",
        )
        self.assertEqual(
            resolve_socket_path({}, 1234),
            Path("/tmp/pda-agent-1234/agent.sock"),
        )

    def test_profile_registration_and_capture_are_isolated(self) -> None:
        personal = self.connect()
        tiaash = self.connect()
        try:
            self.assertTrue(self.register(personal, "personal")["ok"])
            self.assertTrue(self.register(tiaash, "tiaash")["ok"])
            personal_result = self.request(
                personal,
                {"version": 1, "type": "capture.create", "text": "private personal"},
            )
            tiaash_result = self.request(
                tiaash,
                {"version": 1, "type": "capture.create", "text": "private work"},
            )

            self.assertTrue(personal_result["ok"])
            self.assertTrue(tiaash_result["ok"])
            records = MarkdownStore(self.root / "workspace").list_captures()
            self.assertEqual(
                {record.profile for record in records},
                {"personal", "work-tiaash"},
            )
        finally:
            personal.close()
            tiaash.close()

    def test_task_operations_are_scoped_to_registered_profile(self) -> None:
        personal = self.connect()
        tiaash = self.connect()
        try:
            self.register(personal, "personal")
            self.register(tiaash, "tiaash")
            submitted = self.request(
                personal,
                {
                    "version": 1,
                    "type": "task.submit",
                    "description": "private task",
                },
            )
            task_id = submitted["result"]["task_id"]

            self.assertEqual(
                self.request(
                    tiaash,
                    {"version": 1, "type": "profile.register", "profile": "tiaash"},
                )["result"]["profile"],
                "tiaash",
            )
            self.assertEqual(
                self.request(tiaash, {"version": 1, "type": "task.list"})["result"][
                    "tasks"
                ],
                [],
            )
            denied = self.request(
                tiaash,
                {"version": 1, "type": "task.cancel", "task_id": task_id},
            )
            self.assertFalse(denied["ok"])
            cancelled = self.request(
                personal,
                {"version": 1, "type": "task.cancel", "task_id": task_id},
            )
            self.assertEqual(cancelled["result"]["status"], "cancelled")
        finally:
            personal.close()
            tiaash.close()

    def test_v1_allowlist_and_manual_handoff_behaviors(self) -> None:
        connection = self.connect()
        try:
            status = self.request(
                connection,
                {"version": 1, "type": "profile.status"},
            )
            self.assertFalse(status["ok"])
            self.register(connection, "personal")

            handoff = self.request(
                connection,
                {
                    "version": 1,
                    "type": "handoff.prepare",
                    "text": "draft for review",
                },
            )
            self.assertTrue(handoff["result"]["manual_copy_only"])
            self.assertFalse(handoff["result"]["auto_submit"])
            self.assertTrue(handoff["result"]["approval_required"])
            approval_id = handoff["result"]["approval_id"]

            approval = self.request(
                connection,
                {
                    "version": 1,
                    "type": "approval.respond",
                    "approval_id": approval_id,
                    "approved": True,
                },
            )
            self.assertTrue(approval["result"]["recorded"])
            duplicate_approval = self.request(
                connection,
                {
                    "version": 1,
                    "type": "approval.respond",
                    "approval_id": approval_id,
                    "approved": True,
                },
            )
            self.assertFalse(duplicate_approval["ok"])

            blocked = self.request(
                connection,
                {
                    "version": 1,
                    "type": "handoff.prepare",
                    "text": "my password is secret",
                },
            )
            self.assertFalse(blocked["ok"])

            workflow = self.request(
                connection,
                {
                    "version": 1,
                    "type": "workflow.resume",
                    "workflow_id": "not-configured",
                },
            )
            self.assertEqual(workflow["result"]["status"], "unavailable")

            unknown = self.request(
                connection,
                {"version": 1, "type": "shell.execute"},
            )
            self.assertFalse(unknown["ok"])
        finally:
            connection.close()

    def test_oversized_and_duplicate_json_requests_are_rejected(self) -> None:
        connection = self.connect()
        try:
            stream = connection.makefile("rwb")
            payload = b" " * (MAX_PAYLOAD_BYTES + 1) + b"\n"
            stream.write(payload)
            stream.flush()
            response = json.loads(stream.readline())
            self.assertFalse(response["ok"])
            self.assertIn("256 KiB", response["error"])
        finally:
            connection.close()

        duplicate = self.connect()
        try:
            stream = duplicate.makefile("rwb")
            stream.write(
                b'{"version":1,"type":"profile.register","profile":"personal",'
                b'"profile":"tiaash"}\n'
            )
            stream.flush()
            response = json.loads(stream.readline())
            self.assertFalse(response["ok"])
            self.assertIn("Duplicate", response["error"])
        finally:
            duplicate.close()

    def test_rotating_log_is_private_and_does_not_need_workspace(self) -> None:
        logger = configure_rotating_logger(state_home=self.root / "state")
        logger.info("test event")
        for handler in logger.handlers:
            handler.flush()

        log_dir = self.root / "state" / "personal-agent-os" / "logs"
        log_file = log_dir / "pda-agentd.log"
        self.assertEqual(log_dir.stat().st_mode & 0o777, 0o700)
        self.assertEqual(log_file.stat().st_mode & 0o777, 0o600)
        self.assertIn("test event", log_file.read_text(encoding="utf-8"))

    def test_rotated_logs_remain_private(self) -> None:
        logger = configure_rotating_logger(state_home=self.root / "rotated-state")
        handler = logger.handlers[0]
        handler.maxBytes = 1
        logger.info("first rotation event")
        logger.info("second rotation event")
        handler.flush()

        log_dir = self.root / "rotated-state" / "personal-agent-os" / "logs"
        log_files = list(log_dir.glob("pda-agentd.log*"))
        self.assertGreaterEqual(len(log_files), 2)
        self.assertTrue(all(path.stat().st_mode & 0o777 == 0o600 for path in log_files))


if __name__ == "__main__":
    unittest.main()
