from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ProviderRequest:
    capability: str
    text: str
    profile: str
    approved: bool = False


@dataclass(frozen=True)
class ProviderResponse:
    success: bool
    text: str
    error: str | None = None


class ProviderUnavailableError(RuntimeError):
    pass


class ProviderQuotaError(RuntimeError):
    pass


class Provider(Protocol):
    def execute(self, request: ProviderRequest) -> ProviderResponse:
        ...
