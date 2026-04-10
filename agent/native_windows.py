from __future__ import annotations

import ctypes
import platform
import time
from ctypes import wintypes
from dataclasses import dataclass


INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_ABSOLUTE = 0x8000
SW_RESTORE = 9


IS_WINDOWS = platform.system() == "Windows" and hasattr(ctypes, "WinDLL")
user32 = ctypes.WinDLL("user32", use_last_error=True) if IS_WINDOWS else None


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUT_UNION)]


class RECT(ctypes.Structure):
    _fields_ = [
        ("left", wintypes.LONG),
        ("top", wintypes.LONG),
        ("right", wintypes.LONG),
        ("bottom", wintypes.LONG),
    ]


@dataclass
class WindowBounds:
    left: int
    top: int
    right: int
    bottom: int
    title: str
    hwnd: int

    @property
    def width(self):
        return max(0, self.right - self.left)

    @property
    def height(self):
        return max(0, self.bottom - self.top)


def _get_window_text(hwnd: int) -> str:
    if not user32:
        return ""
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, len(buffer))
    return buffer.value


def get_foreground_window_bounds() -> WindowBounds | None:
    if not user32:
        return None
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    rect = RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return None
    return WindowBounds(
        left=rect.left,
        top=rect.top,
        right=rect.right,
        bottom=rect.bottom,
        title=_get_window_text(hwnd),
        hwnd=hwnd,
    )


def get_window_bounds_by_title_match(title_fragment: str) -> WindowBounds | None:
    if not user32:
        return None
    matches: list[WindowBounds] = []

    if not hasattr(ctypes, "WINFUNCTYPE"):
        return None

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def enum_proc(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        title = _get_window_text(hwnd)
        if title_fragment.lower() in title.lower():
            rect = RECT()
            if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                matches.append(
                    WindowBounds(
                        left=rect.left,
                        top=rect.top,
                        right=rect.right,
                        bottom=rect.bottom,
                        title=title,
                        hwnd=hwnd,
                    )
                )
        return True

    user32.EnumWindows(enum_proc, 0)
    if not matches:
        return None
    matches.sort(key=lambda item: item.width * item.height, reverse=True)
    return matches[0]


def ensure_foreground(title_fragment: str = "chrome") -> WindowBounds | None:
    if not user32:
        return None
    current = get_foreground_window_bounds()
    if current and title_fragment.lower() in current.title.lower():
        return current

    target = get_window_bounds_by_title_match(title_fragment)
    if not target:
        return current

    user32.ShowWindow(target.hwnd, SW_RESTORE)
    user32.SetForegroundWindow(target.hwnd)
    time.sleep(0.08)
    return get_foreground_window_bounds()


def compute_screen_point(element_box: dict, page_metrics: dict, window_bounds: WindowBounds) -> tuple[int, int]:
    left_border = max(0.0, (page_metrics["outerWidth"] - page_metrics["innerWidth"]) / 2.0)
    top_chrome = max(0.0, page_metrics["outerHeight"] - page_metrics["innerHeight"] - left_border)
    dpr = max(1.0, float(page_metrics.get("devicePixelRatio") or 1.0))

    x_css = float(page_metrics["screenX"]) + left_border + float(element_box["x"]) + float(element_box["width"]) / 2.0
    y_css = float(page_metrics["screenY"]) + top_chrome + float(element_box["y"]) + float(element_box["height"]) / 2.0

    x = int(round(x_css * dpr))
    y = int(round(y_css * dpr))
    return x, y


def point_in_bounds(x: int, y: int, bounds: WindowBounds) -> bool:
    return bounds.left <= x <= bounds.right and bounds.top <= y <= bounds.bottom


def _normalize_absolute(x: int, y: int) -> tuple[int, int]:
    if not user32:
        return 0, 0
    screen_width = user32.GetSystemMetrics(0) - 1
    screen_height = user32.GetSystemMetrics(1) - 1
    abs_x = int(x * 65535 / max(1, screen_width))
    abs_y = int(y * 65535 / max(1, screen_height))
    return abs_x, abs_y


def native_click(x: int, y: int):
    if not user32:
        return
    abs_x, abs_y = _normalize_absolute(x, y)
    extra = ctypes.c_ulong(0)
    inputs = (INPUT * 3)()
    inputs[0].type = INPUT_MOUSE
    inputs[0].mi = MOUSEINPUT(abs_x, abs_y, 0, MOUSEEVENTF_MOVE | MOUSEEVENTF_ABSOLUTE, 0, ctypes.pointer(extra))
    inputs[1].type = INPUT_MOUSE
    inputs[1].mi = MOUSEINPUT(abs_x, abs_y, 0, MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_ABSOLUTE, 0, ctypes.pointer(extra))
    inputs[2].type = INPUT_MOUSE
    inputs[2].mi = MOUSEINPUT(abs_x, abs_y, 0, MOUSEEVENTF_LEFTUP | MOUSEEVENTF_ABSOLUTE, 0, ctypes.pointer(extra))
    user32.SendInput(len(inputs), ctypes.byref(inputs), ctypes.sizeof(INPUT))


def native_keypress(vk_code: int):
    if not user32:
        return
    extra = ctypes.c_ulong(0)
    inputs = (INPUT * 2)()
    inputs[0].type = INPUT_KEYBOARD
    inputs[0].ki = KEYBDINPUT(vk_code, 0, 0, 0, ctypes.pointer(extra))
    inputs[1].type = INPUT_KEYBOARD
    inputs[1].ki = KEYBDINPUT(vk_code, 0, KEYEVENTF_KEYUP, 0, ctypes.pointer(extra))
    user32.SendInput(len(inputs), ctypes.byref(inputs), ctypes.sizeof(INPUT))
