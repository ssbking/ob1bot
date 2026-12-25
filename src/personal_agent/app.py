import importlib.util


def main() -> int:
    if importlib.util.find_spec("gi") is None:
        print("Error: GTK 4 is unavailable. Install python3-gi and gir1.2-gtk-4.0.")
        return 1

    try:
        import gi

        gi.require_version("Gtk", "4.0")
        from gi.repository import GLib, Gtk
    except (ImportError, ValueError) as exc:
        print(f"Error: GTK 4 could not be loaded: {exc}")
        return 1

    from .ui.window import PersonalAgentApplication

    application = PersonalAgentApplication()
    return application.run([])
