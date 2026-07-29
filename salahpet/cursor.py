"""Nudging the mouse pointer.

`CGWarpMouseCursorPosition` moves the pointer without synthesising any input
events, which is why it needs no Accessibility permission. That is a real
distinction rather than a loophole: posting fake clicks or reading keystrokes
goes through `CGEventPost` and the event taps, which *are* gated, and this
module deliberately does none of that. It can move the pointer and read where
it is -- nothing else.

pyobjc is optional. Without it every call here is a no-op and the pet simply
never kicks the cursor.
"""

from __future__ import annotations

try:
    import Quartz

    HAVE_QUARTZ = True
except ImportError:  # pragma: no cover - depends on the install
    HAVE_QUARTZ = False


def pointer() -> tuple[float, float] | None:
    """Where the pointer is, in screen coordinates."""
    if not HAVE_QUARTZ:
        return None
    location = Quartz.CGEventGetLocation(Quartz.CGEventCreate(None))
    return float(location.x), float(location.y)


def button_held() -> bool:
    """True while a mouse button is down.

    Warping the pointer in the middle of a drag would drop whatever the user is
    dragging in some other application, so the kick sits those out.
    """
    if not HAVE_QUARTZ:
        return False
    state = Quartz.kCGEventSourceStateCombinedSessionState
    return any(
        Quartz.CGEventSourceButtonState(state, button)
        for button in (Quartz.kCGMouseButtonLeft, Quartz.kCGMouseButtonRight)
    )


def warp(x: float, y: float) -> None:
    """Put the pointer here."""
    if HAVE_QUARTZ:
        Quartz.CGWarpMouseCursorPosition(Quartz.CGPointMake(x, y))
