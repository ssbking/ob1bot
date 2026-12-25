import sys
import unittest
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.core.permissions import validate_profile_scope
from personal_agent.core.profiles import is_valid_profile


class ProfilesTest(unittest.TestCase):
    def test_sample_profiles_are_valid(self) -> None:
        self.assertTrue(is_valid_profile("personal"))
        self.assertTrue(is_valid_profile("work-tiaash"))
        self.assertTrue(is_valid_profile("projects"))

    def test_profile_isolation_requires_explicit_shared_scope(self) -> None:
        self.assertEqual(validate_profile_scope("personal"), "personal")
        self.assertEqual(validate_profile_scope("projects", True), "shared")

    def test_invalid_profile_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unknown profile"):
            validate_profile_scope("unknown")


if __name__ == "__main__":
    unittest.main()
