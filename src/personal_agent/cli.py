import argparse
import importlib.util
import shutil
import sys
from datetime import date

from . import __version__
from .config import resolve_workspace
from .core.capture import capture_text
from .core.permissions import validate_profile_scope
from .core.profiles import SAMPLE_PROFILES
from .core.search import search_captures
from .storage.markdown_store import MarkdownStore


def _check_python() -> tuple[bool, str]:
    supported = sys.version_info >= (3, 11)
    return supported, f"Python {sys.version.split()[0]}"


def _check_gtk() -> tuple[bool, str]:
    if importlib.util.find_spec("gi") is None:
        return False, "PyGObject (gi) is not available"

    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import Gtk

        version = getattr(Gtk, "get_major_version", lambda: 0)()
        return True, f"GTK {version}.x / PyGObject {getattr(gi, '__version__', 'unknown')}"
    except (ImportError, ValueError) as exc:
        return False, f"GTK 4 introspection is unavailable ({exc})"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="personal-agent",
        description="Local-first Personal Agent OS",
    )
    parser.add_argument("--version", action="store_true", help="Print the application version")
    parser.add_argument("--doctor", action="store_true", help="Report environment prerequisites")
    parser.add_argument(
        "--workspace",
        help="Workspace root (overrides PERSONAL_AGENT_WORKSPACE)",
    )

    subparsers = parser.add_subparsers(dest="command")

    capture_parser = subparsers.add_parser("capture", help="Capture text into a profile")
    capture_parser.add_argument("text", help="Text to preserve unchanged")
    capture_parser.add_argument("--profile", default="personal", choices=SAMPLE_PROFILES)
    capture_parser.add_argument("--source", default="cli")

    list_parser = subparsers.add_parser("list", help="List captures")
    list_parser.add_argument("--profile", default="personal", choices=SAMPLE_PROFILES)
    list_parser.add_argument("--all-profiles", action="store_true")

    search_parser = subparsers.add_parser("search", help="Search captures")
    search_parser.add_argument("query", nargs="?", default="")
    search_parser.add_argument("--profile", default="personal", choices=SAMPLE_PROFILES)
    search_parser.add_argument("--all-profiles", action="store_true")
    search_parser.add_argument("--from-date", help="ISO date, for example 2026-12-25")
    search_parser.add_argument("--to-date", help="ISO date, for example 2026-12-25")

    subparsers.add_parser("profiles", help="List available local profiles")
    subparsers.add_parser("ui", help="Launch the GTK desktop interface")

    subparsers.add_parser("providers", help="List capability registry status")

    route_parser = subparsers.add_parser(
        "route",
        help="Exercise the mock provider route; no network access",
    )
    route_parser.add_argument("capability", choices=("summarize",))
    route_parser.add_argument("text", help="Text for the mock provider")
    route_parser.add_argument("--profile", default="personal", choices=SAMPLE_PROFILES)
    route_parser.add_argument(
        "--approve",
        action="store_true",
        help="Explicitly approve outbound preview in the mock boundary",
    )

    slm_parser = subparsers.add_parser(
        "slm",
        help="Use the optional local llama.cpp adapter",
    )
    slm_parser.add_argument("text", help="Text to process locally")
    slm_parser.add_argument("--profile", default="personal", choices=SAMPLE_PROFILES)
    slm_parser.add_argument(
        "--enable-local",
        action="store_true",
        help="Opt in to a configured local model for this invocation",
    )
    slm_parser.add_argument("--server-url")
    slm_parser.add_argument("--llama-cli")
    slm_parser.add_argument("--model")
    slm_parser.add_argument("--approved", action="store_true")
    return parser


def _parse_date(value: str | None) -> date | None:
    if value is None:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date: {value}") from exc


def _selected_profile(args: argparse.Namespace) -> str:
    all_profiles = getattr(args, "all_profiles", False)
    profile = getattr(args, "profile", "personal")
    return validate_profile_scope(profile, all_profiles)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.version:
        print(__version__)
        return 0

    if args.doctor:
        python_ok, python_status = _check_python()
        gtk_ok, gtk_status = _check_gtk()
        xvfb_status = "available" if shutil.which("xvfb-run") else "not found (optional)"

        print(f"Python prerequisite: {'OK' if python_ok else 'FAIL'} - {python_status}")
        print(f"GTK 4 prerequisite: {'OK' if gtk_ok else 'FAIL'} - {gtk_status}")
        print(f"Xvfb: {xvfb_status}")

        if gtk_ok:
            print("No providers or network services are enabled.")
        else:
            print(
                "Install the distro packages: "
                "python3-gi python3-gi-cairo gir1.2-gtk-4.0"
            )

        return 0 if python_ok else 1

    if args.command:
        workspace = resolve_workspace(args.workspace)

        try:
            if args.command == "capture":
                result = capture_text(
                    workspace,
                    args.text,
                    args.profile,
                    args.source,
                )
                print(f"Captured {args.profile}: {result.path}")
                return 0

            if args.command == "list":
                scope = _selected_profile(args)
                profile = None if scope == "shared" else scope
                records = MarkdownStore(workspace).list_captures(profile)
                for record in records:
                    print(
                        f"{record.timestamp.isoformat()} "
                        f"[{record.profile}] "
                        f"{record.path}"
                    )
                return 0

            if args.command == "search":
                scope = _selected_profile(args)
                profile = None if scope == "shared" else scope
                records = search_captures(
                    workspace,
                    args.query,
                    profile,
                    _parse_date(args.from_date),
                    _parse_date(args.to_date),
                )
                for record in records:
                    print(
                        f"{record.timestamp.isoformat()} "
                        f"[{record.profile}] "
                        f"{record.path}"
                    )
                return 0

            if args.command == "profiles":
                for profile in SAMPLE_PROFILES:
                    print(profile)
                return 0

            if args.command == "ui":
                from .app import main as app_main

                return app_main()

            if args.command == "providers":
                from .routing.registry import CapabilityRegistry

                for capability in CapabilityRegistry().list():
                    state = "enabled" if capability.enabled else "disabled"
                    print(
                        f"{capability.capability} "
                        f"{capability.provider} "
                        f"{state} "
                        f"privacy={capability.privacy_class}"
                    )
                return 0

            if args.command == "route":
                from .providers.mock_provider import MockProvider
                from .routing.registry import CapabilityRegistry
                from .routing.router import CapabilityRouter

                router = CapabilityRouter(CapabilityRegistry(), MockProvider())
                response = router.route(
                    args.capability,
                    args.text,
                    args.profile,
                    args.approve,
                )
                print(response.text)
                return 0

            if args.command == "slm":
                from .providers.base import ProviderRequest
                from .providers.slm_adapter import SlmAdapter

                adapter = SlmAdapter(
                    enabled=args.enable_local,
                    server_url=args.server_url,
                    cli_path=args.llama_cli,
                    model_path=args.model,
                )
                response = adapter.execute(
                    ProviderRequest(
                        capability="summarize",
                        text=args.text,
                        profile=args.profile,
                        approved=args.approved,
                    )
                )
                print(response.text)
                return 0
        except (OSError, RuntimeError, ValueError, UnicodeDecodeError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    build_parser().print_help()
    return 0
