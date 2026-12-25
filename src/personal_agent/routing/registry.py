from dataclasses import dataclass


@dataclass(frozen=True)
class Capability:
    capability: str
    provider: str
    integration_method: str
    free_tier_status: str
    verification_date: str
    privacy_class: str
    region_availability: str
    quota_notes: str
    context_limits: str
    enabled: bool
    fallback: str


MOCK_SUMMARIZE = Capability(
    capability="summarize",
    provider="mock-provider",
    integration_method="in-process test adapter",
    free_tier_status="mock only; no external service",
    verification_date="2026-12-25",
    privacy_class="ordinary",
    region_availability="local",
    quota_notes="unlimited in tests; no network",
    context_limits="not applicable",
    enabled=True,
    fallback="local-only",
)


class CapabilityRegistry:
    def __init__(self, capabilities: tuple[Capability, ...] = (MOCK_SUMMARIZE,)):
        self._capabilities = {item.capability: item for item in capabilities}

    def get(self, capability: str) -> Capability | None:
        return self._capabilities.get(capability)

    def list(self) -> tuple[Capability, ...]:
        return tuple(self._capabilities.values())
