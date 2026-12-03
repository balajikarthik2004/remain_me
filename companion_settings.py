"""Settings and focus controls for the shared desktop app."""

import tkinter as tk
from tkinter import ttk
from queue import Empty

from companion_reminders import CARE_LABELS
from companion_windows import AWAKE_IDLE_SECONDS, HOTKEY_LABELS


class SettingsWindow:
    def __init__(self, app):
        self.app = app
        self.window = tk.Toplevel(app.root)
        self.window.withdraw()
        self.window.title("Desktop Companion Settings")
        self.window.resizable(False, False)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.bind("<Escape>", lambda event: self.close())

        container = ttk.Frame(self.window, padding=16)
        container.pack(fill="both", expand=True)
        self.tabs = ttk.Notebook(container)
        self.tabs.pack(fill="both", expand=True)

        self.character = tk.StringVar(self.window, app.current_char)
        self.size = tk.StringVar(self.window, app.size_name)
        self.motion = tk.StringVar(self.window, "Stay in place" if app.sit_silently else
                                   "Bottom roam" if app.gravity_enabled else "Free roam")
        self.bubbles = tk.BooleanVar(self.window, app.show_bubbles)
        self.reduced = tk.BooleanVar(self.window, app.reduced_motion)
        self.awake = tk.BooleanVar(self.window, app.jiggler.active)
        self.awake_input = tk.BooleanVar(self.window, app.awake_input_enabled)
        self.enabled = tk.BooleanVar(self.window, app.reminders_enabled)
        self.intervals = {key: tk.StringVar(self.window, str(minutes))
                          for key, minutes in app.care.intervals.items()}
        self.reminder_actions = {
            key: tk.BooleanVar(self.window, key in app.care.actions) for key in CARE_LABELS
        }
        self.shortcuts = {key: tk.StringVar(self.window, text) for key, text in app.shortcuts.items()}
        self.minutes = tk.StringVar(self.window, str(app.focus_minutes))
        self.focus_status = tk.StringVar(self.window)
        self.status = tk.StringVar(self.window)

        self._build_companion()
        self._build_reminders()
        self._build_shortcuts()
        self._build_focus()
        ttk.Label(container, textvariable=self.status, wraplength=375).pack(anchor="w", pady=(10, 5))
        buttons = ttk.Frame(container)
        buttons.pack(anchor="e")
        self.apply_button = ttk.Button(buttons, text="Apply", command=self.apply)
        self.apply_button.pack(side="left", padx=(0, 8))
        ttk.Button(buttons, text="Close", command=self.close).pack(side="left")
        self.refresh_focus()
        if app.unavailable_shortcuts:
            self.status.set(f"Unavailable shortcuts: {', '.join(app.unavailable_shortcuts)}")

    def _tab(self, title):
        tab = ttk.Frame(self.tabs, padding=15)
        self.tabs.add(tab, text=title)
        return tab

    @staticmethod
    def _field(tab, row, label, field):
        ttk.Label(tab, text=label).grid(row=row, column=0, sticky="w", padx=(0, 18), pady=5)
        field.grid(row=row, column=1, sticky="ew")

    def _build_companion(self):
        tab = self._tab("Companion")
        for row, (label, value, choices) in enumerate((
            ("Character", self.character, tuple(self.app.CHARACTER_MENU)),
            ("Size", self.size, tuple(self.app.SIZES)),
            ("Movement", self.motion, ("Bottom roam", "Free roam", "Stay in place")),
        )):
            self._field(tab, row, label, ttk.Combobox(tab, width=18, state="readonly",
                                                     textvariable=value, values=choices))
        for row, (label, value) in enumerate((("Speech bubbles", self.bubbles),
                                               ("Reduce motion", self.reduced)), 3):
            ttk.Checkbutton(tab, text=label, variable=value).grid(row=row, columnspan=2, sticky="w", pady=5)
        ttk.Checkbutton(tab, text="Awake mode (keeps Windows and the display awake)", variable=self.awake,
                        command=lambda: self.app.set_awake_mode(self.awake.get())).grid(
                            row=5, columnspan=2, sticky="w", pady=5)
        ttk.Checkbutton(tab, text=f"Simulate input after {AWAKE_IDLE_SECONDS} seconds idle",
                        variable=self.awake_input).grid(row=6, columnspan=2, sticky="w")
        ttk.Label(tab, text="Mouse nudges move the pointer one pixel. Ctrl goes only to Desktop Companion.",
                  wraplength=340).grid(row=7, columnspan=2, sticky="w", pady=(4, 0))

    def _build_reminders(self):
        tab = self.reminders_tab = self._tab("Reminders")
        ttk.Checkbutton(tab, text="Automatic reminders", variable=self.enabled).grid(
            row=0, columnspan=2, sticky="w")
        ttk.Label(tab, text="Reminder").grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Label(tab, text="Minutes").grid(row=1, column=1, sticky="w", pady=(10, 0))
        for row, (key, label) in enumerate(CARE_LABELS.items(), 2):
            ttk.Checkbutton(tab, text=label, variable=self.reminder_actions[key]).grid(
                row=row, column=0, sticky="w", padx=(0, 18), pady=5)
            ttk.Spinbox(tab, from_=1, to=180, textvariable=self.intervals[key], width=8).grid(
                row=row, column=1, sticky="ew")

    def _build_shortcuts(self):
        tab = self.shortcuts_tab = self._tab("Shortcuts")
        for row, (key, label) in enumerate(HOTKEY_LABELS.items()):
            self._field(tab, row, label, ttk.Entry(tab, textvariable=self.shortcuts[key], width=22))
        ttk.Label(tab, text="Enter a combination such as Ctrl+Alt+P. Leave a field blank to disable it.",
                  wraplength=340).grid(row=4, columnspan=2, sticky="w", pady=(8, 0))

    def _build_focus(self):
        self.focus_tab = self._tab("Focus")
        self._field(self.focus_tab, 0, "Length (minutes)", ttk.Spinbox(
            self.focus_tab, from_=1, to=180, textvariable=self.minutes, width=8))
        ttk.Label(self.focus_tab, text="Your companion stays in place and holds automatic reminders until you finish.",
                  wraplength=330).grid(row=1, columnspan=2, sticky="w", pady=8)
        ttk.Label(self.focus_tab, textvariable=self.focus_status).grid(row=2, columnspan=2, sticky="w", pady=6)
        buttons = ttk.Frame(self.focus_tab)
        buttons.grid(row=3, columnspan=2, sticky="w")
        self.start_button = ttk.Button(buttons, text="Start focus", command=self.start)
        self.start_button.pack(side="left", padx=(0, 8))
        self.stop_button = ttk.Button(buttons, text="End early", command=self.app.end_focus)
        self.stop_button.pack(side="left")

    @staticmethod
    def _read_minutes(value, label, minimum):
        try:
            minutes = int(value.get())
        except ValueError:
            minutes = -1
        if not minimum <= minutes <= 180:
            raise ValueError(f"{label} must be a whole number from {minimum} to 180.")
        return minutes

    def start(self):
        try:
            minutes = self._read_minutes(self.minutes, "Focus length", 1)
        except ValueError as error:
            self.status.set(str(error))
            return
        self.status.set("")
        self.app.start_focus(minutes)

    def refresh_focus(self):
        remaining = self.app.focus_remaining()
        running = remaining is not None
        self.start_button.state(["disabled" if running else "!disabled"])
        self.stop_button.state(["!disabled" if running else "disabled"])
        if running:
            minutes, seconds = divmod(remaining, 60)
            self.focus_status.set(f"Time remaining  {minutes:02}:{seconds:02}")
        else:
            self.focus_status.set(self.app.focus_status)

    def apply(self):
        error_tab = self.reminders_tab
        try:
            intervals = {key: self._read_minutes(value, CARE_LABELS[key], 1)
                         for key, value in self.intervals.items()}
            actions = {key for key, checked in self.reminder_actions.items() if checked.get()}
            error_tab = self.focus_tab
            minutes = self._read_minutes(self.minutes, "Focus length", 1)
            error_tab = self.shortcuts_tab
            shortcuts, unavailable = self.app.hotkeys.configure({key: value.get() for key, value in self.shortcuts.items()})
        except ValueError as error:
            self.tabs.select(error_tab)
            self.status.set(str(error))
            return
        except Empty:
            self.tabs.select(self.shortcuts_tab)
            self.status.set("The Windows shortcut service did not respond. Try applying again.")
            return
        self.app.shortcuts = shortcuts
        self.app.unavailable_shortcuts = unavailable
        for key, text in shortcuts.items():
            self.shortcuts[key].set(text)
        self.app.focus_minutes = minutes
        self.app.awake_input_enabled = self.awake_input.get()
        self.app.apply_companion_settings(self.character.get(), self.size.get(), self.motion.get(),
                                          self.bubbles.get(), self.reduced.get())
        saved = self.app.set_care_schedule(intervals, self.enabled.get(), actions=actions)
        if saved:
            self.close()
            return
        self.status.set("Applied for this session. Settings could not be saved. Try applying again.")

    def show(self, tab=None):
        if tab == "focus":
            self.tabs.select(self.focus_tab)
        elif tab == "reminders":
            self.tabs.select(self.reminders_tab)
        position = not self.window.winfo_viewable()
        self.window.deiconify()
        if position:
            self.app.position_dialog(self.window)
        self.window.lift()
        self.window.focus_set()

    def close(self):
        self.app.settings = None
        self.window.destroy()
