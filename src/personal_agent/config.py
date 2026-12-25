import os
import tomllib
from pathlib import Path
from typing import Mapping


DEFAULT_WORKSPACE = Path.home() / "WorkGraph"
WORKSPACE_ENV_VAR = "PERSONAL_AGENT_WORKSPACE"


def load_default_settings(root: Path) -> dict:
    settings_path = root / "config" / "default-settings.toml"
    if not settings_path.is_file():
        return {}

    with settings_path.open("rb") as handle:
        return tomllib.load(handle)


def resolve_workspace(
    root: str | Path | None = None,
    environ: Mapping[str, str] | None = None,
) -> Path:
    values = os.environ if environ is None else environ
    selected = root
    if selected is None:
        selected = values.get(WORKSPACE_ENV_VAR)
    if selected is None:
        selected = DEFAULT_WORKSPACE

    return Path(selected).expanduser().resolve()
