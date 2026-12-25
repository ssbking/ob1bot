import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@unittest.skipUnless(importlib.util.find_spec("gi") is not None, "PyGObject is not installed")
@unittest.skipUnless(os.environ.get("DISPLAY"), "No display available; use xvfb-run")
class GtkUiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        cls.Gtk = Gtk

    def test_window_constructs_and_capture_search_remain_integrated(self) -> None:
        from personal_agent.ui.window import PersonalAgentApplication, PersonalAgentWindow

        with tempfile.TemporaryDirectory() as tempdir:
            application = PersonalAgentApplication()
            window = PersonalAgentWindow(application=application)
            window.workspace = Path(tempdir)
            window.profile.set_active_id("personal")
            window.capture_text.get_buffer().set_text("Headless UI capture")
            window.on_capture(None)

            window.search_entry.set_text("Headless")
            window.on_search(None)

            results = window.results.get_buffer()
            text = results.get_text(results.get_start_iter(), results.get_end_iter(), True)
            self.assertIn("Headless UI capture", text)

            window.destroy()
            application.quit()


if __name__ == "__main__":
    unittest.main()
