import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from ..core.profiles import is_valid_profile
from .workspace import UnsafeWorkspaceError, Workspace


HEADER_START = "<!-- personal-agent-capture\n"
HEADER_END = "-->\n"


@dataclass(frozen=True)
class CaptureRecord:
    capture_id: str
    timestamp: datetime
    profile: str
    source: str
    text: str
    path: Path | None = None


class MarkdownStore:
    def __init__(self, workspace_root: str | Path):
        self.workspace = Workspace(workspace_root)
        self.workspace.ensure_existing_or_create()

    def save_capture(self, record: CaptureRecord) -> Path:
        if not is_valid_profile(record.profile):
            raise ValueError(f"Unknown profile: {record.profile}")

        relative_directory = (
            f"profiles/{record.profile}/captures/"
            f"{record.timestamp.strftime('%Y/%m')}"
        )
        directory = self.workspace.ensure_directory(relative_directory)
        timestamp_name = record.timestamp.strftime("%Y%m%dT%H%M%SZ")
        short_id = record.capture_id.replace("-", "")[:8]
        candidate = directory / f"{timestamp_name}-{short_id}.md"
        counter = 1
        while candidate.exists():
            candidate = directory / f"{timestamp_name}-{short_id}-{counter}.md"
            counter += 1

        metadata = {
            "capture_id": record.capture_id,
            "timestamp": record.timestamp.isoformat(),
            "profile": record.profile,
            "source": record.source,
        }
        document = HEADER_START + json.dumps(metadata, ensure_ascii=False) + "\n" + HEADER_END + record.text
        candidate.write_text(document, encoding="utf-8", newline="")
        return candidate

    def list_captures(self, profile: str | None = None) -> list[CaptureRecord]:
        if profile is not None and not is_valid_profile(profile):
            raise ValueError(f"Unknown profile: {profile}")

        if profile is None:
            directories: Iterable[Path] = []
            for profile_id in ("personal", "work-tiaash", "projects"):
                captures = self.workspace.root / "profiles" / profile_id / "captures"
                if captures.is_dir():
                    directories = (*directories, *captures.rglob("*.md"))
        else:
            captures = self.workspace.root / "profiles" / profile / "captures"
            directories = captures.rglob("*.md") if captures.is_dir() else []

        records = []
        for path in directories:
            if not path.is_file():
                continue
            try:
                record = self._read_capture(path)
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
                continue
            records.append(record)

        return sorted(records, key=lambda item: item.timestamp, reverse=True)

    def _read_capture(self, path: Path) -> CaptureRecord:
        if path.is_symlink():
            raise UnsafeWorkspaceError(f"Refusing symbolic-link capture: {path}")

        document = path.read_text(encoding="utf-8")
        if not document.startswith(HEADER_START):
            raise ValueError("Missing capture metadata")

        end = document.find(HEADER_END, len(HEADER_START))
        if end < 0:
            raise ValueError("Missing capture metadata terminator")

        metadata_text = document[len(HEADER_START):end]
        metadata = json.loads(metadata_text.strip())
        text = document[end + len(HEADER_END):]

        timestamp = datetime.fromisoformat(metadata["timestamp"])
        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        profile = metadata["profile"]
        if not is_valid_profile(profile):
            raise ValueError(f"Unknown profile: {profile}")

        capture_id = metadata["capture_id"]
        source = metadata["source"]
        if not isinstance(capture_id, str) or not isinstance(source, str):
            raise ValueError("Invalid capture metadata")

        return CaptureRecord(
            capture_id=capture_id,
            timestamp=timestamp,
            profile=profile,
            source=source,
            text=text,
            path=path,
        )
