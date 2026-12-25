from datetime import date
from pathlib import Path

from ..storage.markdown_store import CaptureRecord, MarkdownStore


def search_captures(
    workspace_root: str | Path,
    query: str,
    profile: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
) -> list[CaptureRecord]:
    records = MarkdownStore(workspace_root).list_captures(profile)
    needle = query.casefold()

    results = []
    for record in records:
        capture_date = record.timestamp.date()
        if from_date is not None and capture_date < from_date:
            continue
        if to_date is not None and capture_date > to_date:
            continue
        if needle and needle not in record.text.casefold():
            continue
        results.append(record)

    return results
