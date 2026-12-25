import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.cli import _check_python
from personal_agent.config import resolve_workspace


class EnvironmentTest(unittest.TestCase):
    def test_supported_python_check_is_deterministic(self) -> None:
        ok, status = _check_python()
        self.assertIsInstance(ok, bool)
        self.assertIn("Python ", status)

    def test_package_layout_exists(self) -> None:
        root = Path(__file__).resolve().parents[1]
        self.assertTrue((root / "src" / "personal_agent" / "__main__.py").is_file())
        self.assertTrue((root / "scripts" / "check_environment.sh").is_file())
        self.assertTrue((root / "config" / "default-settings.toml").is_file())

    def test_workspace_environment_override_is_resolved_without_touching_home(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            override = str(Path(tempdir) / "notes")
            resolved = resolve_workspace(environ={"PERSONAL_AGENT_WORKSPACE": override})
            self.assertEqual(resolved, Path(override).resolve())


if __name__ == "__main__":
    unittest.main()
