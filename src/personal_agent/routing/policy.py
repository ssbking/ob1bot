import re
from dataclasses import dataclass


SENSITIVE_PATTERNS = (
    r"\bpassword\b",
    r"\bcredential[s]?\b",
    r"\bapi[- ]?key\b",
    r"\bsecret\b",
    r"\bssn\b",
    r"\bsocial security\b",
    r"\bpassport\b",
    r"\bcredit card\b",
    r"\bbank account\b",
    r"\bprivate diary\b",
    r"\bconfidential\b",
)

PUBLIC_MARKERS = ("[public]", "public:")


@dataclass(frozen=True)
class PrivacyClassification:
    privacy_class: str
    reason: str


class ApprovalRequiredError(PermissionError):
    pass


class SensitiveDataError(PermissionError):
    pass


def classify_privacy(text: str) -> PrivacyClassification:
    folded = text.casefold()
    if any(marker in folded for marker in PUBLIC_MARKERS):
        return PrivacyClassification(
            privacy_class="public",
            reason="Content is explicitly marked public.",
        )
    for pattern in SENSITIVE_PATTERNS:
        if re.search(pattern, folded):
            return PrivacyClassification(
                privacy_class="sensitive",
                reason="Content matches a sensitive-information marker.",
            )
    return PrivacyClassification(
        privacy_class="ordinary",
        reason="No sensitive-information marker was detected.",
    )


def require_preview(text: str, approved: bool) -> PrivacyClassification:
    classification = classify_privacy(text)
    if classification.privacy_class == "sensitive":
        raise SensitiveDataError(
            "Sensitive content is blocked from outbound provider routing."
        )
    if not approved:
        raise ApprovalRequiredError(
            "Outbound content requires explicit approval; no content was sent."
        )
    return classification
