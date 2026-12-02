"""Independent care reminders driven by elapsed time."""

import time


CARE_LABELS = {
    "water": "Drink water",
    "posture": "Stretch and check posture",
    "eye": "Rest your eyes",
    "walk": "Stand up and walk",
    "coffee": "Take a short break",
}
CARE_DEFAULTS = dict(zip(CARE_LABELS, (30, 45, 20, 60, 90)))
SNOOZE_MINUTES = 5


def read_intervals(state):
    saved = state.get("reminder_intervals")
    if not isinstance(saved, dict):
        legacy = state.get("reminder_interval_mins")
        return dict.fromkeys(CARE_LABELS, legacy) if type(legacy) is int and 1 <= legacy <= 180 else CARE_DEFAULTS.copy()
    return {
        key: value if type(value := saved.get(key)) is int and 0 <= value <= 180 else default
        for key, default in CARE_DEFAULTS.items()
    }


def read_care_preferences(state):
    intervals = read_intervals(state)
    saved = state.get("reminder_actions")
    if isinstance(saved, list):
        actions = {key for key in saved if isinstance(key, str) and key in CARE_LABELS}
    else:
        actions = {key for key, minutes in intervals.items() if minutes > 0}
    return {key: minutes or CARE_DEFAULTS[key] for key, minutes in intervals.items()}, actions


class CareSchedule:
    def __init__(self, intervals, enabled, clock=time.monotonic, *, actions=None):
        self.clock = clock
        self.intervals = {}
        self.enabled = False
        self.due = {}
        self.snoozed = {}
        self.configure(intervals, enabled, actions=actions)

    def configure(self, intervals, enabled, *, actions=None):
        now = self.clock()
        selected = {key for key, minutes in intervals.items() if minutes > 0}
        if actions is not None:
            selected.intersection_update(actions)
        scheduled = selected if enabled else set()
        self.snoozed = {
            key: entry for key, entry in self.snoozed.items()
            if entry[1] or (key in scheduled and intervals[key] == self.intervals.get(key))
        }
        self.due = {
            key: self.due[key] if key in self.due and minutes == self.intervals.get(key) else now + minutes * 60
            for key, minutes in intervals.items() if key in scheduled
        }
        self.intervals = intervals.copy()
        self.actions = selected
        self.enabled = enabled

    def next_due(self, *, manual_only=False):
        deadlines = {} if manual_only else {key: (deadline, False) for key, deadline in self.due.items()}
        deadlines.update({key: entry for key, entry in self.snoozed.items() if entry[1] or not manual_only})
        if deadlines:
            key = min(deadlines, key=lambda name: deadlines[name][0])
            deadline, manual = deadlines[key]
            if deadline <= self.clock():
                return key, manual
        return None

    def resolve(self, key, action, *, manual=False):
        now = self.clock()
        if action == "snooze":
            self.snoozed[key] = (now + SNOOZE_MINUTES * 60, manual or self.snoozed.get(key, (0, False))[1])
            return
        self.snoozed.pop(key, None)
        if key in self.due:
            period = self.intervals[key] * 60
            if action == "skip":
                deadline = self.due[key]
                if deadline <= now:
                    self.due[key] += (int((now - deadline) // period) + 1) * period
            else:
                self.due[key] = now + period
