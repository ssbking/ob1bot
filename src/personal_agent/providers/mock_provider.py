from .base import (
    Provider,
    ProviderQuotaError,
    ProviderRequest,
    ProviderResponse,
    ProviderUnavailableError,
)


class MockProvider:
    """Deterministic offline test adapter. It never performs network I/O."""

    def __init__(self, failure: str | None = None):
        self.failure = failure

    def execute(self, request: ProviderRequest) -> ProviderResponse:
        if request.capability != "summarize":
            return ProviderResponse(
                success=False,
                text="",
                error="unsupported capability",
            )
        if self.failure == "unavailable":
            raise ProviderUnavailableError("mock provider unavailable")
        if self.failure == "quota":
            raise ProviderQuotaError("mock quota exhausted")
        if self.failure == "malformed":
            return ProviderResponse(success=True, text="")

        preview = request.text.strip()
        if len(preview) > 160:
            preview = preview[:157] + "..."
        return ProviderResponse(
            success=True,
            text=f"[mock summary for {request.profile}] {preview}",
        )
