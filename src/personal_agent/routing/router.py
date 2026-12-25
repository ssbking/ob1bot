from .policy import ApprovalRequiredError, classify_privacy, require_preview
from .registry import CapabilityRegistry
from ..providers.base import Provider, ProviderRequest, ProviderResponse


class ProviderDisabledError(PermissionError):
    pass


class UnsupportedCapabilityError(ValueError):
    pass


class CapabilityRouter:
    def __init__(self, registry: CapabilityRegistry, provider: Provider):
        self.registry = registry
        self.provider = provider

    def route(
        self,
        capability: str,
        text: str,
        profile: str,
        approved: bool = False,
    ) -> ProviderResponse:
        record = self.registry.get(capability)
        if record is None:
            raise UnsupportedCapabilityError(f"No registered capability: {capability}")
        if not record.enabled:
            raise ProviderDisabledError(
                f"Provider {record.provider} is disabled; no content was sent."
            )

        if getattr(self.provider, "local_only", False):
            classification = classify_privacy(text)
            if classification.privacy_class != "public" and not approved:
                raise ApprovalRequiredError(
                    "Local model processing requires explicit approval."
                )
        else:
            require_preview(text, approved)
        response = self.provider.execute(
            ProviderRequest(
                capability=capability,
                text=text,
                profile=profile,
                approved=approved,
            )
        )
        if not response.success:
            raise RuntimeError(response.error or "provider returned failure")
        if response.text == "":
            raise RuntimeError("provider returned a malformed response")
        return response
