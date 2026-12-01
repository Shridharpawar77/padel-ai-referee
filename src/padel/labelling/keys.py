"""Turn OpenCV key codes (cv2.waitKeyEx) into key names.

Special keys have different codes on macOS (Cocoa), Linux (GTK or Qt) and
Windows, so every special key is listed for all three. Every tool also gives
each action a letter key, because arrow codes are the least reliable.
"""

from __future__ import annotations

SPECIAL_KEYS = {
    # macOS Cocoa              Linux GTK/Qt        Windows
    63234: "left",             65361: "left",      2424832: "left",
    63235: "right",            65363: "right",     2555904: "right",
    63232: "up",               65362: "up",        2490368: "up",
    63233: "down",             65364: "down",      2621440: "down",
    127: "backspace",          65288: "backspace", 8: "backspace",
    13: "enter", 10: "enter",  65293: "enter",
    9: "tab",                  65289: "tab",
    27: "esc",
    32: "space",
}

# Linux reports modifier state (NumLock, CapsLock) in bits above the low 16.
LOW_16_BITS = 0xFFFF
FIRST_PRINTABLE, LAST_PRINTABLE = 33, 126


def key_name(code: int) -> str | None:
    """Name of a cv2.waitKeyEx code: "left", "enter", "space", "a", ","...; None for no key or unknown."""
    if code < 0:
        return None
    if code in SPECIAL_KEYS:
        return SPECIAL_KEYS[code]
    low = code & LOW_16_BITS
    if low in SPECIAL_KEYS:
        return SPECIAL_KEYS[low]
    if FIRST_PRINTABLE <= low <= LAST_PRINTABLE:
        return chr(low)
    return None
