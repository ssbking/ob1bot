import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gtk

from ..config import resolve_workspace
from ..core.capture import capture_text
from ..core.profiles import SAMPLE_PROFILES
from ..core.search import search_captures


class PersonalAgentApplication(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="com.github.ssbking.ob1bot")
        self.connect("activate", self.on_activate)

    def on_activate(self, application):
        window = PersonalAgentWindow(application=application)
        window.present()


class PersonalAgentWindow(Gtk.ApplicationWindow):
    def __init__(self, application):
        super().__init__(application=application, title="Personal Agent OS")
        self.set_default_size(760, 620)
        self.workspace = resolve_workspace()

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_margin_top(12)
        root.set_margin_bottom(12)
        root.set_margin_start(12)
        root.set_margin_end(12)
        self.set_child(root)

        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.append(header)

        header.append(Gtk.Label(label="Profile"))
        self.profile = Gtk.ComboBoxText()
        for profile in SAMPLE_PROFILES:
            self.profile.append(profile, profile)
        self.profile.set_active_id("personal")
        header.append(self.profile)

        capture_label = Gtk.Label(label="Capture")
        capture_label.set_xalign(0)
        root.append(capture_label)

        capture_scroll = Gtk.ScrolledWindow()
        capture_scroll.set_min_content_height(160)
        capture_scroll.set_vexpand(False)
        self.capture_text = Gtk.TextView()
        self.capture_text.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        capture_scroll.set_child(self.capture_text)
        root.append(capture_scroll)

        capture_button = Gtk.Button(label="Capture")
        capture_button.connect("clicked", self.on_capture)
        root.append(capture_button)

        search_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        root.append(search_row)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_hexpand(True)
        self.search_entry.set_placeholder_text("Search the selected profile")
        self.search_entry.connect("activate", self.on_search)
        search_row.append(self.search_entry)
        search_button = Gtk.Button(label="Search")
        search_button.connect("clicked", self.on_search)
        search_row.append(search_button)

        results_scroll = Gtk.ScrolledWindow()
        results_scroll.set_vexpand(True)
        results_scroll.set_min_content_height(220)
        self.results = Gtk.TextView(editable=False, cursor_visible=False)
        self.results.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
        results_scroll.set_child(self.results)
        root.append(results_scroll)

        self.status = Gtk.Label(label="Ready")
        self.status.set_xalign(0)
        self.status.set_wrap(True)
        root.append(self.status)

    def _selected_profile(self) -> str:
        return self.profile.get_active_id() or "personal"

    def on_capture(self, _button):
        buffer = self.capture_text.get_buffer()
        text = buffer.get_text(buffer.get_start_iter(), buffer.get_end_iter(), True)
        try:
            result = capture_text(
                self.workspace,
                text,
                self._selected_profile(),
                "desktop",
            )
        except (OSError, ValueError) as exc:
            self.status.set_text(f"Capture failed: {exc}")
            return

        self.status.set_text(f"Captured note: {result.path}")
        buffer.set_text("")
        self.on_search(None)

    def on_search(self, _widget):
        query = self.search_entry.get_text()
        try:
            records = search_captures(
                self.workspace,
                query,
                self._selected_profile(),
            )
        except (OSError, ValueError) as exc:
            self.status.set_text(f"Search failed: {exc}")
            return

        buffer = self.results.get_buffer()
        if not records:
            buffer.set_text("No matching captures.")
            self.status.set_text("Search complete: no matches")
            return

        lines = []
        for record in records:
            lines.append(
                f"{record.timestamp.isoformat()} [{record.profile}] {record.path}\n"
                f"{record.text}"
            )
        buffer.set_text("\n\n".join(lines))
        self.status.set_text(f"Search complete: {len(records)} match(es)")
