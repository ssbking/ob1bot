import io
import json
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPOSITORY_ROOT))
sys.path.insert(0, str(REPOSITORY_ROOT / "src"))

from native_host import host
from personal_agent.ipc.server import AgentService, AgentUnixServer


def encode_frame(message: dict) -> bytes:
    payload = json.dumps(message, ensure_ascii=False).encode("utf-8")
    return struct.pack("=I", len(payload)) + payload


def decode_frames(payload: bytes) -> list[dict]:
    frames = []
    offset = 0
    while offset < len(payload):
        length = struct.unpack("=I", payload[offset : offset + 4])[0]
        offset += 4
        frames.append(json.loads(payload[offset : offset + length]))
        offset += length
    return frames


class NativeHostTest(unittest.TestCase):
    def test_native_messaging_frames_forward_to_daemon_and_stdout_is_json_only(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            root = Path(tempdir)
            socket_path = root / "runtime" / "agent.sock"
            server = AgentUnixServer(
                socket_path,
                service=AgentService(root / "workspace"),
            )
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                input_bytes = b"".join(
                    [
                        encode_frame(
                            {
                                "version": 1,
                                "type": "profile.register",
                                "profile": "personal",
                            }
                        ),
                        encode_frame(
                            {"version": 1, "type": "profile.status"}
                        ),
                    ]
                )
                output = io.BytesIO()
                status = host.run(
                    io.BytesIO(input_bytes),
                    output,
                    socket_path=socket_path,
                )

                self.assertEqual(status, 0)
                responses = decode_frames(output.getvalue())
                self.assertEqual(len(responses), 2)
                self.assertTrue(all(response["ok"] for response in responses))
                self.assertEqual(responses[1]["result"]["profile"], "personal")
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)

    def test_native_host_rejects_oversized_frame(self) -> None:
        input_bytes = struct.pack("=I", 256 * 1024 + 1)
        output = io.BytesIO()

        status = host.run(io.BytesIO(input_bytes), output, socket_path="/unused")

        self.assertEqual(status, 1)
        response = decode_frames(output.getvalue())[0]
        self.assertFalse(response["ok"])
        self.assertIn("256 KiB", response["error"])

    def test_manifest_permissions_and_exact_origin(self) -> None:
        root = Path(__file__).resolve().parents[1]
        manifest = json.loads((root / "extension" / "manifest.json").read_text())
        self.assertEqual(
            set(manifest["permissions"]),
            {"sidePanel", "nativeMessaging", "storage", "activeTab"},
        )
        self.assertNotIn("host_permissions", manifest)

        from deploy.install_native_host import render_manifest

        with tempfile.TemporaryDirectory() as tempdir:
            executable = Path(tempdir) / "host.py"
            executable.write_text("#!/usr/bin/env python3\n", encoding="utf-8")
            executable.chmod(0o755)
            extension_id = "a" * 32
            rendered = render_manifest(executable, extension_id)
            self.assertEqual(
                rendered["allowed_origins"],
                [f"chrome-extension://{extension_id}/"],
            )
            with self.assertRaisesRegex(ValueError, "32 characters"):
                render_manifest(executable, "*")

    def test_deploy_writes_exact_manifest_and_never_overwrites(self) -> None:
        repository_root = Path(__file__).resolve().parents[1]
        manifest_dir = Path(tempfile.mkdtemp(prefix="pda-host-manifest-"))
        host_path = repository_root / "native_host" / "host.py"
        extension_id = "b" * 32
        command = [
            sys.executable,
            str(repository_root / "deploy" / "install_native_host.py"),
            "--extension-id",
            extension_id,
            "--host-path",
            str(host_path),
            "--manifest-dir",
            str(manifest_dir),
        ]
        try:
            installed = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(installed.returncode, 0, installed.stderr)
            manifest_path = manifest_dir / "com.pda.agent.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["allowed_origins"],
                [f"chrome-extension://{extension_id}/"],
            )
            self.assertEqual(manifest["path"], str(host_path))
            original = manifest_path.read_text(encoding="utf-8")

            repeated = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(repeated.returncode, 1)
            self.assertEqual(manifest_path.read_text(encoding="utf-8"), original)
            self.assertEqual(list(manifest_dir.glob(".*.tmp")), [])

            replacement_command = list(command)
            extension_id_index = replacement_command.index("--extension-id") + 1
            replacement_command[extension_id_index] = "c" * 32
            replacement = subprocess.run(
                [*replacement_command, "--replace"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(replacement.returncode, 0, replacement.stderr)
            replaced = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                replaced["allowed_origins"],
                [f"chrome-extension://{'c' * 32}/"],
            )
            self.assertNotEqual(manifest_path.read_text(encoding="utf-8"), original)
            self.assertEqual(list(manifest_dir.glob(".*.tmp")), [])
        finally:
            for item in manifest_dir.iterdir():
                item.unlink()
            manifest_dir.rmdir()

    def test_origin_pattern_is_strict(self) -> None:
        self.assertIsNotNone(
            host.ORIGIN_PATTERN.fullmatch(f"chrome-extension://{'a' * 32}/")
        )
        self.assertIsNone(host.ORIGIN_PATTERN.fullmatch("chrome-extension://*/"))


if __name__ == "__main__":
    unittest.main()
