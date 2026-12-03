"""Windows regression checks for the shared app's interactive workflows."""

import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import call, patch
from uuid import uuid4

from companion_reminders import CARE_DEFAULTS, CareSchedule, read_care_preferences, read_intervals
from companion_robot import ROBOT_ACTIONS, ROBOT_FINISHES, render_pip
from companion_windows import CompanionInstance, HOTKEY_DEFAULTS, WorkArea, enable_monitor_dpi_awareness, kernel32, user32
import desktop_companion as companion
import companion_windows as windows


class AwakeInputTests(unittest.TestCase):
    def test_nudges_only_when_awake_idle_and_input_is_released(self):
        awake = windows.AwakeMode()
        with (patch.object(windows, "monotonic", return_value=100),
              patch.object(windows.kernel32, "SetThreadExecutionState", return_value=1),
              patch.object(windows, "session_is_idle", return_value=True) as idle,
              patch.object(windows.user32, "GetAsyncKeyState", return_value=0) as held,
              patch.object(windows.user32, "GetCursorPos", return_value=1),
              patch.object(windows, "one_pixel_nudge",
                           side_effect=lambda point, direction: windows.MouseInput(dx=100 + direction)),
              patch.object(windows.user32, "SendInput", return_value=1) as send):
            self.assertFalse(awake.nudge_if_idle(100))
            awake.set_active(True)
            self.assertFalse(awake.nudge_if_idle(139))
            idle.side_effect = (True, False)
            self.assertFalse(awake.nudge_if_idle(140))
            idle.side_effect = None
            held.return_value = 0x8000
            self.assertFalse(awake.nudge_if_idle(141))
            held.return_value = 0
            send.assert_not_called()
            self.assertTrue(awake.nudge_if_idle(142))
            count, pointer, size = send.call_args.args
            event = ctypes.cast(pointer, ctypes.POINTER(windows.MouseInputEvent)).contents
            self.assertEqual((count, event.type, event.mouse.dx), (1, windows.INPUT_MOUSE, 101))
            self.assertEqual(size, 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
            self.assertFalse(awake.nudge_if_idle(181))
            self.assertTrue(awake.nudge_if_idle(182))
            event = ctypes.cast(send.call_args.args[1], ctypes.POINTER(windows.MouseInputEvent)).contents
            self.assertEqual(event.mouse.dx, 99)
            awake.set_active(False)
            self.assertFalse(awake.nudge_if_idle(300))

    def test_absolute_nudge_stays_inside_the_current_monitor_and_cursor_clip(self):
        monitor_bounds = wintypes.RECT(-1920, 0, 0, 1080)
        clip_bounds = wintypes.RECT(-1920, 0, -100, 1080)
        metrics = {76: -1920, 77: 0, 78: 3840, 79: 1080}

        def monitor_info(handle, pointer):
            ctypes.cast(pointer, ctypes.POINTER(windows.MonitorInfo)).contents.bounds = monitor_bounds
            return 1

        def cursor_clip(pointer):
            ctypes.memmove(pointer, ctypes.byref(clip_bounds), ctypes.sizeof(clip_bounds))
            return 1

        with (patch.object(windows.user32, "MonitorFromPoint", return_value=1),
              patch.object(windows.user32, "GetMonitorInfoW", side_effect=monitor_info),
              patch.object(windows.user32, "GetClipCursor", side_effect=cursor_clip),
              patch.object(windows.user32, "GetSystemMetrics", side_effect=metrics.__getitem__)):
            for origin, direction, expected in ((-1920, -1, -1919), (-101, 1, -102), (-300, 1, -299)):
                with self.subTest(origin=origin):
                    target = windows.one_pixel_nudge(wintypes.POINT(origin, 321), direction)
                    self.assertEqual(target.flags, 0xC001)
                    self.assertEqual(target.dx * 3840 // 65536 - 1920, expected)
                    self.assertEqual(target.dy * 1080 // 65536, 321)
            clip_bounds.left = -101
            self.assertIsNone(windows.one_pixel_nudge(wintypes.POINT(-101, 321), 1))

    def test_session_input_restarts_the_full_idle_wait(self):
        last_input_tick = 20_000

        def get_last_input(pointer):
            ctypes.cast(pointer, ctypes.POINTER(windows.LastInputInfo)).contents.tick = last_input_tick
            return 1

        with (patch.object(windows.user32, "GetLastInputInfo", side_effect=get_last_input),
              patch.object(windows.kernel32, "GetTickCount") as tick):
            tick.return_value = 59_999
            self.assertFalse(windows.session_is_idle())
            tick.return_value = 60_000
            self.assertTrue(windows.session_is_idle())
            last_input_tick = 60_000
            self.assertFalse(windows.session_is_idle())
            tick.return_value = 99_999
            self.assertFalse(windows.session_is_idle())
            tick.return_value = 100_000
            self.assertTrue(windows.session_is_idle())

class ReminderTests(unittest.TestCase):
    def test_independent_deadlines_snooze_skip_and_done(self):
        now = 0
        schedule = CareSchedule({"water": 10, "eye": 12}, True, clock=lambda: now)
        now = 601
        self.assertEqual(schedule.next_due(), ("water", False))
        schedule.resolve("water", "snooze")
        now = 730
        self.assertEqual(schedule.next_due(), ("eye", False))
        schedule.resolve("eye", "skip")
        self.assertEqual(schedule.due["eye"], 1440)
        now = 901
        self.assertEqual(schedule.next_due(), ("water", False))
        schedule.resolve("water", "done")
        self.assertEqual(schedule.due["water"], 1501)

    def test_existing_interval_migrates_and_reminders_can_be_disabled(self):
        self.assertEqual(read_intervals({}), CARE_DEFAULTS)
        migrated = read_intervals({"reminder_interval_mins": 15})
        self.assertEqual(set(migrated.values()), {15})
        schedule = CareSchedule(migrated, True, clock=lambda: 0)
        schedule.resolve("water", "snooze")
        schedule.resolve("eye", "snooze", manual=True)
        schedule.configure(migrated, False)
        self.assertEqual(set(schedule.snoozed), {"eye"})
        self.assertFalse(schedule.due)

    def test_manual_snooze_keeps_its_origin_after_editing_settings(self):
        now = 0
        schedule = CareSchedule({"water": 1, "eye": 2}, True, clock=lambda: now)
        schedule.resolve("eye", "snooze", manual=True)
        schedule.configure({"water": 1, "eye": 0}, True)
        now = 300
        self.assertEqual(schedule.next_due(), ("water", False))
        self.assertEqual(schedule.next_due(manual_only=True), ("eye", True))
        schedule.resolve("eye", "snooze", manual=True)
        schedule.configure({"water": 1, "eye": 0}, False)
        now += 300
        self.assertEqual(schedule.next_due(), ("eye", True))

    def test_disabled_actions_keep_intervals_and_start_fresh_when_selected(self):
        intervals, actions = read_care_preferences({"reminder_intervals": {"water": 0, "eye": 7}})
        self.assertNotIn("water", actions)
        self.assertEqual(intervals["water"], CARE_DEFAULTS["water"])
        now = 0
        schedule = CareSchedule(intervals, True, clock=lambda: now, actions=actions)
        schedule.resolve("eye", "snooze")
        now = 100
        schedule.configure(intervals, True, actions=actions - {"eye"})
        self.assertNotIn("eye", schedule.due)
        self.assertNotIn("eye", schedule.snoozed)
        self.assertEqual(schedule.intervals["eye"], 7)
        schedule.configure(intervals, True, actions=actions)
        self.assertEqual(schedule.due["eye"], 100 + 7 * 60)
        self.assertEqual(schedule.due["walk"], intervals["walk"] * 60)
        self.assertEqual(read_care_preferences({"reminder_actions": []})[1], set())


class RobotTests(unittest.TestCase):
    def test_actions_animate_and_respect_reduce_motion(self):
        for action in ROBOT_ACTIONS:
            with self.subTest(action=action):
                def frame(age, animate):
                    return render_pip((80, 74), frame=age, age=age, pose=action, animate=animate)

                self.assertNotEqual(frame(0, True).tobytes(), frame(7, True).tobytes())
                self.assertEqual(frame(0, False).tobytes(), frame(7, False).tobytes())
                self.assertEqual(frame(7, True).size, (80, 74))
        self.assertEqual(len({render_pip((80, 74), finish=finish).tobytes() for finish in ROBOT_FINISHES}),
                         len(ROBOT_FINISHES))


class WindowsWorkflows(unittest.TestCase):
    def test_duplicate_process_requests_show(self):
        name = rf"Local\DesktopCompanion.Test.{uuid4()}"
        with CompanionInstance(name) as instance:
            self.assertTrue(instance.primary)
            self.assertFalse(instance.requested_show())
            code = (
                "import sys\nfrom companion_windows import CompanionInstance\n"
                "with CompanionInstance(sys.argv[1]) as instance:\n"
                "    assert not instance.primary\n"
            )
            subprocess.run([sys.executable, "-B", "-c", code, name], check=True)
            self.assertTrue(instance.requested_show())
            self.assertFalse(instance.requested_show())

    def test_settings_focus_and_monitor_recovery(self):
        enable_monitor_dpi_awareness()
        with TemporaryDirectory(prefix="desktop-companion-tests-") as folder:
            path = Path(folder) / "state.json"
            path.write_text(json.dumps({"character": "Cat", "reminder_interval_mins": 15}), encoding="utf-8")
            app = companion.DesktopCompanionApp(state_file=path)
            try:
                self._exercise_app(app, path)
            finally:
                app.quit_app()

    def _exercise_app(self, app, path):
        errors = []
        app.root.report_callback_exception = lambda *error: errors.append(error)

        def turn():
            app.root.after(200, app.root.quit)
            app.root.mainloop()
            self.assertFalse(errors)

        turn()
        self.assertGreater(app.frame, 0)
        self.assertFalse(app.jiggler.active)
        with (patch.object(app.jiggler, "nudge_if_idle", return_value=True) as nudge,
              patch.object(app.root, "focus_displayof", return_value=None) as focus,
              patch.object(app.root, "after")):
            app.jiggler.active = True
            try:
                app._check_controls()
                nudge.assert_called_once()
                focus.assert_called_once()
                delivered = []
                focus.return_value = SimpleNamespace(event_generate=delivered.append)
                app._check_controls()
                self.assertEqual(delivered, ["<KeyPress-Control_L>", "<KeyRelease-Control_L>"])
                app.awake_input_enabled = False
                app._check_controls()
                self.assertEqual(nudge.call_count, 2)
                app.awake_input_enabled = True
                with patch.object(app, "focus_deadline", float("inf")):
                    app._check_controls()
                self.assertEqual(nudge.call_count, 2)
            finally:
                app.jiggler.active = False
                app.awake_input_enabled = True
        with patch.object(kernel32, "SetThreadExecutionState", return_value=1) as execution_state:
            app.toggle_jiggler()
            self.assertTrue(app.jiggler.active)
            self.assertTrue(app.tray_icon.title.endswith("Awake Mode On"))
            awake_item = next(item for item in app.tray_icon.menu if item.text.startswith("Awake Mode"))
            self.assertTrue(awake_item.checked)
            app.toggle_visibility()
            app.tray_icon.menu(app.tray_icon)
            turn()
            self.assertTrue(app.visible)
            self.assertTrue(app.jiggler.active)
            app.toggle_jiggler()
            self.assertFalse(app.jiggler.active)
            self.assertFalse(awake_item.checked)
            self.assertEqual(execution_state.call_args_list, [call(0x80000003), call(0x80000000)])
        app.open_settings()
        settings = app.settings
        tab = settings.tabs.nametowidget(settings.tabs.select())
        checkbox = next(widget for widget in tab.winfo_children()
                        if widget.winfo_class() == "TCheckbutton" and widget.cget("text").startswith("Awake mode"))
        with patch.object(kernel32, "SetThreadExecutionState", side_effect=(0, 1, 1)):
            checkbox.invoke()
            self.assertFalse(settings.awake.get())
            self.assertIn("Windows could not turn on Awake mode", settings.status.get())
            checkbox.invoke()
            self.assertTrue(settings.awake.get())
            self.assertEqual(settings.status.get(), "Awake mode is on.")
            checkbox.invoke()
            self.assertFalse(settings.awake.get())
        settings.close()
        self.assertEqual(app.care.intervals["eye"], 15)
        prior_clicks = app.root.bind("<Button-1>")
        menu_event = SimpleNamespace(x_root=app.x + 20, y_root=app.y + 22)

        def menu_label(menu, text):
            return next(label for row in menu.container.winfo_children() for label in row.winfo_children()
                        if label.winfo_class() == "Label" and label.cget("text") == text)

        def choose_menu_item(category, choice):
            app._on_right_click(menu_event)
            menu = app.context_menu
            app.root.update()
            self.assertTrue(menu.win.winfo_viewable())
            menu_label(menu, category).event_generate("<Enter>")
            self.assertTrue(menu.active_submenu.win.winfo_viewable())
            app.root.update()
            menu_label(menu.active_submenu, choice).event_generate("<Button-1>", x=2, y=2)
            self.assertFalse(menu.win.winfo_exists())

        choose_menu_item("Switch Companion", "Pip the Hover Robot")
        self.assertEqual(app.current_char, "Pip")
        self.assertEqual(app.root.bind("<Button-1>"), prior_clicks)

        app.open_settings("reminders")
        settings = app.settings
        self.assertEqual(settings.tabs.select(), str(settings.reminders_tab))
        settings.character.set("Cat")
        settings.intervals["water"].set("invalid")
        settings.apply_button.invoke()
        self.assertTrue(settings.window.winfo_viewable())
        self.assertIn("Drink water", settings.status.get())
        self.assertEqual(app.current_char, "Pip")
        settings.character.set("Pip")
        settings.size.set("Medium")
        settings.reduced.set(True)
        settings.shortcuts["sit"].set("Ctrl+Alt+Shift+F9")
        settings.intervals["water"].set("1")
        posture = next(widget for widget in settings.reminders_tab.winfo_children()
                       if widget.winfo_class() == "TCheckbutton"
                       and widget.cget("text") == "Stretch and check posture")
        posture.invoke()
        self.assertFalse(settings.reminder_actions["posture"].get())
        with patch.object(app, "_save_state", wraps=app._save_state) as save:
            settings.apply_button.invoke()
        save.assert_called_once_with()
        self.assertFalse(settings.window.winfo_exists())
        self.assertIsNone(app.settings)
        self.assertEqual(app.current_char, "Pip")
        self.assertEqual(app.size_name, "Medium")
        self.assertEqual(app.care.intervals["water"], 1)
        self.assertNotIn("posture", app.care.due)
        self.assertEqual(app.care.intervals["posture"], 15)
        self.assertNotIn("posture", json.loads(path.read_text(encoding="utf-8"))["reminder_actions"])
        self.assertTrue(app.reduced_motion)
        choose_menu_item("Pip Actions", "Dance")
        choose_menu_item("Pip Finish", "Orchid")
        self.assertEqual(app.emotion, "Dance")
        self.assertEqual(app.robot_finish, "Orchid")
        starting_movement = app.sit_silently
        sit_hotkey_id = list(HOTKEY_DEFAULTS).index("sit") + 1
        self.assertTrue(user32.PostThreadMessageW(app.hotkeys.thread.native_id, 0x0312, sit_hotkey_id, 0))
        turn()
        self.assertNotEqual(app.sit_silently, starting_movement)
        app.open_settings("reminders")
        settings = app.settings
        self.assertFalse(settings.reminder_actions["posture"].get())
        self.assertEqual(settings.intervals["posture"].get(), "15")
        settings.shortcuts["sit"].set(settings.shortcuts["awake"].get())
        settings.apply_button.invoke()
        self.assertEqual(settings.tabs.select(), str(settings.shortcuts_tab))
        self.assertIn("more than one action", settings.status.get())
        self.assertEqual(app.shortcuts["sit"], "Ctrl+Alt+Shift+F9")
        settings.shortcuts["sit"].set(app.shortcuts["sit"])
        with patch.object(app, "_save_state", return_value=False):
            settings.apply_button.invoke()
        self.assertTrue(settings.window.winfo_viewable())
        self.assertIn("could not be saved", settings.status.get())
        settings.close()

        def click_reminder_button(text):
            dialog = app.reminder_dialog
            card, = dialog.winfo_children()
            buttons = card.winfo_children()[-1].winfo_children()
            next(button for button in buttons if button.cget("text") == text).invoke()
            self.assertFalse(dialog.winfo_exists())

        app.toggle_visibility()
        app.trigger_reminder("water")
        self.assertTrue(app.reminder_dialog.winfo_viewable())
        click_reminder_button("Snooze 5 min")
        self.assertIn("water", app.care.snoozed)
        app.show_companion()
        app.start_focus(1)
        app.care.snoozed["water"] = (0, True)
        app.care.due["eye"] = 0
        turn()
        self.assertEqual(app.active_reminder, ("water", True))
        click_reminder_button("Done")
        turn()
        self.assertIsNone(app.active_reminder)
        app.focus_deadline = 0
        turn()
        self.assertEqual(app.focus_status, "Focus complete!")
        app.care_resume_at = 0
        turn()
        self.assertEqual(app.active_reminder[0], "eye")
        click_reminder_button("Skip")
        self.assertIsNone(app.active_reminder)

        primary = app.area
        left = WorkArea("test-left", -1600, 0, 0, 900)
        with patch.object(companion, "work_areas", return_value=[primary, left]):
            app._on_left_click(SimpleNamespace(x_root=app.x + 100, y_root=app.y + 80))
            app._on_drag(SimpleNamespace(x_root=-350, y_root=400))
            app._on_drag_release(SimpleNamespace(x_root=-350, y_root=400))
        app.root.update_idletasks()
        self.assertEqual(app.area, left)
        self.assertEqual(app.root.winfo_rootx(), -450)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["monitor"], left.name)
        self.assertEqual(saved["monitor_offset"], [1150, 320])

        with patch.object(companion, "work_areas", return_value=[primary]):
            app._refresh_work_areas()
        self.assertEqual(app.area, primary)
        self.assertLessEqual(primary.left, app.x)
        self.assertLessEqual(app.x + app.win_w, primary.right)
        saved = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(saved["shortcuts"]["sit"], "Ctrl+Alt+Shift+F9")
        self.assertEqual(saved["monitor"], primary.name)
        self.assertEqual(saved["character"], "Pip")
        self.assertEqual(saved["robot_finish"], "Orchid")


if __name__ == "__main__":
    unittest.main()
