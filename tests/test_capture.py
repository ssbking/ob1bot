import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.core.capture import capture_text
from personal_agent.storage.markdown_store import MarkdownStore
from personal_agent.storage.workspace import UnsafeWorkspaceError


class CaptureTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tempdir.name) / "workspace"

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_unicode_multiline_capture_is_preserved_exactly(self) -> None:
        original = "  First line\n日本語 café\n\nLast line  "
        result = capture_text(self.workspace, original, "personal", "test")
        record = MarkdownStore(self.workspace).list_captures("personal")[0]

        self.assertEqual(record.text, original)
        self.assertEqual(record.profile, "personal")
        self.assertEqual(record.source, "test")
        self.assertTrue(result.path.is_file())

    def test_duplicate_content_creates_unique_files(self) -> None:
        first = capture_text(self.workspace, "same text", "personal")
        second = capture_text(self.workspace, "same text", "personal")

        self.assertNotEqual(first.path, second.path)
        self.assertEqual(len(MarkdownStore(self.workspace).list_captures("personal")), 2)

    def test_empty_capture_is_rejected(self) -> None:
        for value in ("", " ", "\n\t"):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "must not be empty"):
                    capture_text(self.workspace, value, "personal")

    def test_invalid_profile_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown profile"):
            capture_text(self.workspace, "text", "unknown")

    def test_profile_path_traversal_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown profile"):
            capture_text(self.workspace, "text", "../../outside")

    def test_workspace_file_is_rejected(self) -> None:
        workspace_file = Path(self.tempdir.name) / "workspace-file"
        workspace_file.write_text("not a directory", encoding="utf-8")

        with self.assertRaises(UnsafeWorkspaceError):
            capture_text(workspace_file, "text", "personal")

    def test_missing_workspace_is_created_only_under_explicit_root(self) -> None:
        result = capture_text(self.workspace, "new workspace", "projects")

        self.assertTrue(result.path.is_file())
        self.assertTrue(self.workspace.is_dir())


if __name__ == "__main__":
    unittest.main()
