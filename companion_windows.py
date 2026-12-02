"""Windows integration shared by the desktop companion entry points."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from queue import Empty, Queue
import re
from threading import Thread


kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.SetThreadExecutionState.argtypes = (wintypes.DWORD,)
kernel32.SetThreadExecutionState.restype = wintypes.DWORD

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001
ES_DISPLAY_REQUIRED = 0x00000002


class AwakeMode:
    """Keep Windows and the display awake from the app's UI thread."""

    def __init__(self):
        self.active = False

    def set_active(self, active):
        if active != self.active:
            flags = ES_CONTINUOUS
            if active:
                flags |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            if kernel32.SetThreadExecutionState(flags):
                self.active = active
        return self.active

APP_MUTEX = r"Local\DesktopCompanionSuite"


class CompanionInstance:
    """A second launch signals the running window and exits normally."""

    def __init__(self, name=APP_MUTEX):
        self.event = kernel32.CreateEventW(None, False, False, name + ".Show")
        if not self.event:
            raise ctypes.WinError(ctypes.get_last_error())
        self.mutex = kernel32.CreateMutexW(None, False, name)
        error = ctypes.get_last_error()
        if not self.mutex:
            kernel32.CloseHandle(self.event)
            raise ctypes.WinError(error)
        self.primary = error != 183  # ERROR_ALREADY_EXISTS
        if not self.primary:
            kernel32.SetEvent(self.event)

    def requested_show(self):
        return kernel32.WaitForSingleObject(self.event, 0) == 0

    def watch(self, root, show):
        def poll():
            if self.requested_show():
                show()
            root.after(150, poll)

        poll()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        kernel32.CloseHandle(self.mutex)
        kernel32.CloseHandle(self.event)


@dataclass(frozen=True)
class WorkArea:
    name: str
    left: int
    top: int
    right: int
    bottom: int
    primary: bool = False

    def clamp(self, x, y, width, height):
        return (
            max(self.left, min(x, self.right - width)),
            max(self.top, min(y, self.bottom - height)),
        )

    def distance(self, x, y):
        dx = max(self.left - x, 0, x - self.right + 1)
        dy = max(self.top - y, 0, y - self.bottom + 1)
        return dx * dx + dy * dy


class MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("size", wintypes.DWORD), ("bounds", wintypes.RECT),
        ("work", wintypes.RECT), ("flags", wintypes.DWORD),
        ("device", wintypes.WCHAR * 32),
    ]


MonitorEnum = ctypes.WINFUNCTYPE(
    wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
    ctypes.POINTER(wintypes.RECT), wintypes.LPARAM,
)
user32.EnumDisplayMonitors.argtypes = (
    wintypes.HDC, ctypes.POINTER(wintypes.RECT), MonitorEnum, wintypes.LPARAM,
)
user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MonitorInfo))
user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
user32.GetAncestor.restype = wintypes.HWND
user32.SetWindowPos.argtypes = (
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
)


def enable_monitor_dpi_awareness():
    # Use the same desktop coordinates for Tk pointer events and the Win32 work areas.
    setter = getattr(user32, "SetProcessDpiAwarenessContext", None)
    if setter:
        setter.argtypes = (wintypes.HANDLE,)
        if setter(ctypes.c_void_p(-4)) or setter(ctypes.c_void_p(-3)):
            return
    user32.SetProcessDPIAware()


def work_areas(root):
    areas = []

    @MonitorEnum
    def collect(handle, _dc, _rect, _data):
        info = MonitorInfo()
        info.size = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            work = info.work
            areas.append(WorkArea(info.device, work.left, work.top, work.right,
                                  work.bottom, bool(info.flags & 1)))
        return True

    user32.EnumDisplayMonitors(None, None, collect, 0)
    return areas or [WorkArea("", 0, 0, root.winfo_screenwidth(), root.winfo_screenheight(), True)]


def nearest_work_area(areas, x, y):
    return min(areas, key=lambda area: (area.distance(x, y), not area.primary))


def move_window(window, x, y):
    # Tk interprets negative geometry offsets relative to the right/bottom edge.
    # SetWindowPos takes signed virtual-desktop coordinates on every monitor.
    hwnd = window.winfo_id()
    wrapper = user32.GetAncestor(hwnd, 2) or hwnd  # GA_ROOT
    user32.SetWindowPos(wrapper, None, int(x), int(y), 0, 0, 0x0015)


HOTKEY_DEFAULTS = {"awake": "Ctrl+B", "visibility": "Ctrl+Shift+Q", "gravity": "Ctrl+G", "sit": ""}
HOTKEY_LABELS = {"awake": "Toggle Awake", "visibility": "Hide or show", "gravity": "Floor Gravity", "sit": "Sit Silently"}
MODIFIERS = {"Ctrl": 0x0002, "Alt": 0x0001, "Shift": 0x0004, "Win": 0x0008}


def parse_shortcut(shortcut):
    if not shortcut.strip():
        return "", 0, 0
    *parts, key = [part.strip().upper() for part in shortcut.split("+")]
    names = [name for name in MODIFIERS if name.upper() in parts]
    if not names or len(names) != len(parts) or not re.fullmatch(r"[A-Z0-9]|F(?:[1-9]|1[01])", key):
        raise ValueError("Use at least one modifier (Ctrl, Alt, Shift, Win) and A–Z, 0–9 or F1–F11.")
    virtual_key = ord(key) if len(key) == 1 else 0x6F + int(key[1:])
    return "+".join([*names, key]), sum(MODIFIERS[name] for name in names), virtual_key


class GlobalHotkeys:
    """Own the Win32 message queue on a worker and deliver actions to Tk by polling."""

    def __init__(self):
        self.commands = Queue()
        self.actions = Queue()
        self.requested = {}
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def configure(self, shortcuts, *, allow_conflicts=False):
        registrations = {}
        used = set()
        for action, value in shortcuts.items():
            try:
                text, modifiers, key = parse_shortcut(value)
            except ValueError as error:
                raise ValueError(f"{HOTKEY_LABELS[action]} — {error}") from error
            if text in used:
                raise ValueError(f"{text} is assigned to more than one action.")
            if text:
                used.add(text)
                registrations[action] = (text, modifiers, key)
        response = Queue()
        allowed = {binding[0] for action, binding in registrations.items()
                   if allow_conflicts or self.requested.get(action) == binding[0]}
        self.commands.put((registrations, allowed, response))
        unavailable = response.get(timeout=2)
        conflicts = [text for text in unavailable if text not in allowed]
        if conflicts:
            raise ValueError(f"Shortcut unavailable: {', '.join(conflicts)}. Choose another or leave it blank.")
        normalized = {action: registrations[action][0] if action in registrations else "" for action in shortcuts}
        self.requested = normalized
        return normalized, unavailable

    def drain(self):
        while not self.actions.empty():
            yield self.actions.get_nowait()

    def close(self):
        self.commands.put(None)
        self.thread.join(timeout=2)

    def _run(self):
        ids = {action: index for index, action in enumerate(HOTKEY_DEFAULTS, 1)}
        actions = {index: action for action, index in ids.items()}
        registered = {}
        msg = wintypes.MSG()
        while True:
            while user32.PeekMessageW(ctypes.byref(msg), None, 0x0312, 0x0312, 1):
                action = actions.get(msg.wParam)
                if action in registered:
                    self.actions.put(action)
            try:
                request = self.commands.get(timeout=0.05)
            except Empty:
                continue
            if request is None:
                break
            desired, allowed, response = request
            previous = registered.copy()
            for action in previous:
                if previous[action] != desired.get(action):
                    user32.UnregisterHotKey(None, ids[action])
                    del registered[action]
            unavailable = []
            for action, binding in desired.items():
                if action not in registered:
                    text, modifiers, key = binding
                    if user32.RegisterHotKey(None, ids[action], modifiers | 0x4000, key):
                        registered[action] = binding
                    else:
                        unavailable.append(text)
            if any(text not in allowed for text in unavailable):
                for action in list(registered):
                    if registered[action] != previous.get(action):
                        user32.UnregisterHotKey(None, ids[action])
                        del registered[action]
                for action, binding in previous.items():
                    if action not in registered:
                        _, modifiers, key = binding
                        if user32.RegisterHotKey(None, ids[action], modifiers | 0x4000, key):
                            registered[action] = binding
            response.put(unavailable)
        for action in registered:
            user32.UnregisterHotKey(None, ids[action])
