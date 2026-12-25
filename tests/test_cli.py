import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent import cli


class CliTest(unittest.TestCase):
    def test_version_returns_zero(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(["--version"])

        self.assertEqual(status, 0)
        self.assertRegex(output.getvalue().strip(), r"^\d+\.\d+\.\d+$")

    def test_doctor_reports_prerequisites_without_crashing(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(["--doctor"])

        report = output.getvalue()
        self.assertIn("Python prerequisite:", report)
        self.assertIn("GTK 4 prerequisite:", report)
        self.assertIn("Xvfb:", report)
        self.assertIn(status, (0, 1))

    def test_no_arguments_prints_help(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main([])

        self.assertEqual(status, 0)
        self.assertIn("--version", output.getvalue())
        self.assertIn("--doctor", output.getvalue())

    def test_ui_command_reports_missing_gtk_without_crashing(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(["ui"])

        self.assertIn(status, (0, 1))
        if status == 1:
            self.assertIn("GTK", output.getvalue())

    def test_cli_capture_list_search_profiles_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            output = io.StringIO()
            with redirect_stdout(output):
                capture_status = cli.main(
                    ["--workspace", tempdir, "capture", "CLI café\nsecond line", "--profile", "personal"]
                )

            self.assertEqual(capture_status, 0)
            self.assertIn("Captured personal:", output.getvalue())

            output = io.StringIO()
            with redirect_stdout(output):
                search_status = cli.main(
                    ["--workspace", tempdir, "search", "CAFÉ", "--profile", "personal"]
                )
            self.assertEqual(search_status, 0)
            self.assertIn(".md", output.getvalue())

            output = io.StringIO()
            with redirect_stdout(output):
                profile_status = cli.main(["profiles"])
            self.assertEqual(profile_status, 0)
            self.assertIn("work-tiaash", output.getvalue())

    def test_mock_provider_commands_do_not_use_network(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(["providers"])
        self.assertEqual(status, 0)
        self.assertIn("mock-provider", output.getvalue())

        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(
                ["route", "summarize", "ordinary local text", "--approve"]
            )
        self.assertEqual(status, 0)
        self.assertIn("[mock summary", output.getvalue())

    def test_slm_cli_defaults_to_disabled_mock_fallback(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = cli.main(["slm", "[public] offline note"])

        self.assertEqual(status, 0)
        self.assertIn("local SLM is disabled", output.getvalue())


if __name__ == "__main__":
    unittest.main()
