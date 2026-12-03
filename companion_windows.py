"""Windows integration shared by the desktop companion entry points."""

import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from queue import Empty, Queue
import re
from threading import Thread
from time import monotonic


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
AWAKE_IDLE_SECONDS = 40
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_VIRTUALDESK = 0x4000
MOUSEEVENTF_ABSOLUTE = 0x8000
INPUT_MOUSE = 0
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79
HELD_INPUT_KEYS = (0x01, 0x02, 0x04, 0x05, 0x06, 0x10, 0x11, 0x12, 0x5B, 0x5C)


class LastInputInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]


class MouseInput(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouse_data", wintypes.DWORD),
        ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra_info", ctypes.c_size_t),
    ]


class MouseInputEvent(ctypes.Structure):
    # MOUSEINPUT is the largest member of the Win32 INPUT union.
    _fields_ = [("type", wintypes.DWORD), ("mouse", MouseInput)]


kernel32.GetTickCount.restype = wintypes.DWORD
user32.GetLastInputInfo.argtypes = (ctypes.POINTER(LastInputInfo),)
user32.GetLastInputInfo.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetClipCursor.argtypes = (ctypes.POINTER(wintypes.RECT),)
user32.GetClipCursor.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.GetSystemMetrics.restype = ctypes.c_int
user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(MouseInputEvent), ctypes.c_int)
user32.SendInput.restype = wintypes.UINT


def session_is_idle():
    last = LastInputInfo(size=ctypes.sizeof(LastInputInfo))
    if not user32.GetLastInputInfo(ctypes.byref(last)):
        return False
    elapsed = (kernel32.GetTickCount() - last.tick) & 0xFFFFFFFF
    return AWAKE_IDLE_SECONDS * 1000 <= elapsed < 0x80000000


class AwakeMode:
    """Keep Windows and the display awake from the app's UI thread."""

    def __init__(self):
        self.active = False
        self.next_nudge = 0.0
        self.nudge_direction = 1

    def set_active(self, active):
        if active != self.active:
            flags = ES_CONTINUOUS
            if active:
                flags |= ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            if kernel32.SetThreadExecutionState(flags):
                self.active = active
                if active:
                    self.next_nudge = monotonic() + AWAKE_IDLE_SECONDS
        return self.active

    def nudge_if_idle(self, now):
        if not self.active or now < self.next_nudge or not session_is_idle():
            return False
        if any(user32.GetAsyncKeyState(key) & 0x8000 for key in HELD_INPUT_KEYS):
            return False
        origin = wintypes.POINT()
        if not user32.GetCursorPos(ctypes.byref(origin)):
            return False
        target = one_pixel_nudge(origin, self.nudge_direction)
        if target is None:
            return False
        # Recheck immediately before injecting the movement.
        current = wintypes.POINT()
        if (not user32.GetCursorPos(ctypes.byref(current)) or (current.x, current.y) != (origin.x, origin.y)
                or not session_is_idle()):
            return False
        self.next_nudge = now + AWAKE_IDLE_SECONDS
        event = MouseInputEvent(INPUT_MOUSE, target)
        sent = user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(event)) == 1
        if sent:
            self.nudge_direction = -self.nudge_direction
        return sent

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
user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
user32.MonitorFromPoint.restype = wintypes.HMONITOR
user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
user32.GetAncestor.restype = wintypes.HWND
user32.SetWindowPos.argtypes = (
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
)


def one_pixel_nudge(origin, direction):
    """Build an absolute move so Windows pointer speed cannot round away the pixel."""
    monitor = MonitorInfo(size=ctypes.sizeof(MonitorInfo))
    clip = wintypes.RECT()
    handle = user32.MonitorFromPoint(origin, 0)
    if not handle or not user32.GetMonitorInfoW(handle, ctypes.byref(monitor)):
        return None
    if not user32.GetClipCursor(ctypes.byref(clip)):
        return None
    left, right = max(monitor.bounds.left, clip.left), min(monitor.bounds.right, clip.right)
    x = origin.x + direction
    if not left <= x < right:
        x = origin.x - direction
    if not left <= x < right:
        return None

    desktop_left = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    desktop_top = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    width = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
    height = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
    dx, dy = x - desktop_left, origin.y - desktop_top
    if not (0 <= dx < width <= 65536 and 0 <= dy < height <= 65536):
        return None
    # Target the center of the pixel's interval in Windows' 16-bit absolute space.
    return MouseInput(dx=(2 * dx + 1) * 32768 // width,
                      dy=(2 * dy + 1) * 32768 // height,
                      flags=MOUSEEVENTF_MOVE | MOUSEEVENTF_VIRTUALDESK | MOUSEEVENTF_ABSOLUTE)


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
