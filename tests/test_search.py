import sys
import tempfile
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.core.capture import capture_text
from personal_agent.core.search import search_captures


class SearchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.tempdir.name) / "workspace"

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_search_is_case_insensitive_and_profile_scoped(self) -> None:
        capture_text(self.workspace, "Alpha Personal Note", "personal")
        capture_text(self.workspace, "alpha work note", "work-tiaash")

        personal = search_captures(self.workspace, "PERSONAL", "personal")
        work = search_captures(self.workspace, "ALPHA", "work-tiaash")

        self.assertEqual(len(personal), 1)
        self.assertEqual(personal[0].profile, "personal")
        self.assertEqual(len(work), 1)
        self.assertEqual(work[0].profile, "work-tiaash")

    def test_shared_search_is_explicit_and_returns_multiple_profiles(self) -> None:
        capture_text(self.workspace, "shared alpha", "personal")
        capture_text(self.workspace, "shared alpha", "projects")

        records = search_captures(self.workspace, "alpha", None)

        self.assertEqual({record.profile for record in records}, {"personal", "projects"})

    def test_missing_workspace_returns_empty_search_results(self) -> None:
        records = search_captures(self.workspace, "anything", "personal")

        self.assertEqual(records, [])


if __name__ == "__main__":
    unittest.main()
