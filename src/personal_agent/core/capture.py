from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from ..storage.markdown_store import CaptureRecord, MarkdownStore
from .profiles import is_valid_profile


@dataclass(frozen=True)
class CaptureResult:
    path: Path
    capture_id: str


def capture_text(
    workspace_root: str | Path,
    text: str,
    profile: str,
    source: str = "cli",
) -> CaptureResult:
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Capture text must not be empty")
    if not is_valid_profile(profile):
        raise ValueError(f"Unknown profile: {profile}")
    if not isinstance(source, str) or not source.strip():
        raise ValueError("Capture source must not be empty")
    if "\n" in source or "\r" in source or "\x00" in source:
        raise ValueError("Capture source contains invalid characters")

    timestamp = datetime.now(timezone.utc)
    capture_id = str(uuid4())
    record = CaptureRecord(
        capture_id=capture_id,
        timestamp=timestamp,
        profile=profile,
        source=source.strip(),
        text=text,
    )
    path = MarkdownStore(workspace_root).save_capture(record)
    return CaptureResult(path=path, capture_id=capture_id)
