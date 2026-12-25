import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class InstallerTest(unittest.TestCase):
    def test_dry_run_is_read_only(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            marker = Path(tempdir) / "existing-home-data"
            marker.write_text("keep", encoding="utf-8")
            environ = os.environ.copy()
            environ["HOME"] = tempdir
            completed = subprocess.run(
                ["bash", "install_and_run.sh", "--dry-run"],
                cwd=Path(__file__).resolve().parents[1],
                env=environ,
                text=True,
                capture_output=True,
            )

            self.assertEqual(completed.returncode, 0)
            self.assertIn("no files or packages were changed", completed.stdout)
            self.assertEqual(marker.read_text(encoding="utf-8"), "keep")
            self.assertFalse((Path(tempdir) / ".local").exists())

    def test_unknown_installer_argument_fails(self) -> None:
        completed = subprocess.run(
            ["bash", "install_and_run.sh", "--unknown"],
            cwd=Path(__file__).resolve().parents[1],
            text=True,
            capture_output=True,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("unknown argument", completed.stderr)


if __name__ == "__main__":
    unittest.main()
