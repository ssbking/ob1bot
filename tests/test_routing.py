import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from personal_agent.core.capture import capture_text
from personal_agent.providers.base import (
    ProviderQuotaError,
    ProviderUnavailableError,
)
from personal_agent.providers.mock_provider import MockProvider
from personal_agent.routing.policy import (
    ApprovalRequiredError,
    SensitiveDataError,
    classify_privacy,
)
from personal_agent.routing.registry import CapabilityRegistry, MOCK_SUMMARIZE
from personal_agent.routing.router import CapabilityRouter, ProviderDisabledError


class RoutingTest(unittest.TestCase):
    def test_sensitive_payload_is_classified_and_blocked(self) -> None:
        classification = classify_privacy("My password and API key are here")
        self.assertEqual(classification.privacy_class, "sensitive")

        router = CapabilityRouter(CapabilityRegistry(), MockProvider())
        with self.assertRaises(SensitiveDataError):
            router.route("summarize", "My password is secret", "personal", True)

    def test_outbound_content_requires_explicit_approval(self) -> None:
        router = CapabilityRouter(CapabilityRegistry(), MockProvider())
        with self.assertRaises(ApprovalRequiredError):
            router.route("summarize", "Ordinary text", "personal", False)

    def test_approved_ordinary_content_uses_mock_provider(self) -> None:
        router = CapabilityRouter(CapabilityRegistry(), MockProvider())
        response = router.route("summarize", "Ordinary text", "work-tiaash", True)

        self.assertTrue(response.success)
        self.assertIn("[mock summary for work-tiaash]", response.text)

    def test_disabled_provider_is_never_called(self) -> None:
        class CountingProvider:
            calls = 0

            def execute(self, request):
                self.calls += 1
                return MockProvider().execute(request)

        provider = CountingProvider()
        disabled = replace(MOCK_SUMMARIZE, enabled=False)
        router = CapabilityRouter(CapabilityRegistry((disabled,)), provider)

        with self.assertRaises(ProviderDisabledError):
            router.route("summarize", "Ordinary text", "personal", True)
        self.assertEqual(provider.calls, 0)

    def test_mock_unavailable_quota_and_malformed_responses(self) -> None:
        unavailable = CapabilityRouter(CapabilityRegistry(), MockProvider("unavailable"))
        with self.assertRaises(ProviderUnavailableError):
            unavailable.route("summarize", "text", "personal", True)

        quota = CapabilityRouter(CapabilityRegistry(), MockProvider("quota"))
        with self.assertRaises(ProviderQuotaError):
            quota.route("summarize", "text", "personal", True)

        malformed = CapabilityRouter(CapabilityRegistry(), MockProvider("malformed"))
        with self.assertRaisesRegex(RuntimeError, "malformed"):
            malformed.route("summarize", "text", "personal", True)

    def test_provider_failure_does_not_break_offline_capture(self) -> None:
        with tempfile.TemporaryDirectory() as tempdir:
            router = CapabilityRouter(
                CapabilityRegistry((replace(MOCK_SUMMARIZE, enabled=False),)),
                MockProvider(),
            )
            with self.assertRaises(ProviderDisabledError):
                router.route("summarize", "text", "personal", True)

            result = capture_text(tempdir, "offline note", "personal")
            self.assertTrue(result.path.is_file())


if __name__ == "__main__":
    unittest.main()
