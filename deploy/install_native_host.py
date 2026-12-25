#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path


EXTENSION_ID_PATTERN = re.compile(r"[a-p]{32}\Z")
TEMPLATE_PATH = Path(__file__).with_name("com.pda.agent.json.tmpl")


def render_manifest(host_path: Path, extension_id: str) -> dict:
    if not EXTENSION_ID_PATTERN.fullmatch(extension_id):
        raise ValueError("Extension ID must be exactly 32 characters from a through p")
    if not host_path.is_absolute() or not host_path.is_file() or not os.access(host_path, os.X_OK):
        raise ValueError("Native host path must be an absolute executable file")

    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    escaped_host_path = json.dumps(str(host_path))[1:-1]
    rendered = template.replace("@HOST_PATH@", escaped_host_path)
    rendered = rendered.replace("@EXTENSION_ID@", extension_id)
    manifest = json.loads(rendered)
    if manifest["allowed_origins"] != [f"chrome-extension://{extension_id}/"]:
        raise ValueError("Rendered origin did not match the requested extension ID")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Register the Chrome native messaging host")
    parser.add_argument("--extension-id", required=True)
    parser.add_argument(
        "--host-path",
        type=Path,
        default=Path.home() / ".local/share/personal-agent-os/native_host/host.py",
    )
    parser.add_argument(
        "--manifest-dir",
        type=Path,
        default=Path.home() / ".config/google-chrome/NativeMessagingHosts",
    )
    parser.add_argument(
        "--force",
        "--replace",
        dest="replace",
        action="store_true",
        help="Atomically replace an existing native host manifest",
    )
    args = parser.parse_args(argv)

    try:
        manifest = render_manifest(args.host_path.expanduser().resolve(), args.extension_id)
        destination = args.manifest_dir.expanduser() / "com.pda.agent.json"
        if (destination.exists() or destination.is_symlink()) and not args.replace:
            raise FileExistsError(
                f"{destination} already exists; move it yourself before installing a replacement"
            )
        destination.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=".com.pda.agent.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(json.dumps(manifest, indent=2) + "\n")
        os.chmod(temporary, 0o600)
        try:
            if args.replace:
                os.replace(temporary, destination)
            else:
                os.link(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        print(f"Installed native host manifest: {destination}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"Native host registration failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
