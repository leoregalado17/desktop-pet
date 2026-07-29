"""Finding a window for the pet to stand on.

Uses CGWindowList, which reports the geometry of every window on screen. Only
the *titles* of other applications' windows are gated behind Screen Recording
permission on modern macOS -- owner names and bounds are not -- and this reads
nothing but the owner name and the rectangle.

pyobjc is an optional dependency. Without it, `find_window` simply returns
None for ever and the pet walks on the bottom of the screen as it always did.
"""

from __future__ import annotations

from PySide6.QtCore import QRect

try:
    import Quartz

    HAVE_QUARTZ = True
except ImportError:  # pragma: no cover - depends on the install
    HAVE_QUARTZ = False


# Layer 0 is the ordinary document-window layer. Menu bars, the Dock, the
# notification centre and screenshot overlays all live on other layers, and
# standing on those would be nonsense.
NORMAL_LAYER = 0

# Stage Manager parks a live thumbnail of every backgrounded window in a strip
# down the side of the screen. Those thumbnails are genuine on-screen layer-0
# windows owned by the same application, and CGWindowList exposes nothing that
# tells them apart from the real thing -- same alpha, same store type, same
# sharing state. Size is the only signal: a thumbnail is a small fraction of
# the display, a window you would actually stand on is not.
THUMBNAIL_FRACTION = 0.20


def _minimum_size() -> tuple[float, float]:
    """Smallest window worth standing on, relative to the display."""
    if not HAVE_QUARTZ:
        return (0.0, 0.0)
    try:
        bounds = Quartz.CGDisplayBounds(Quartz.CGMainDisplayID())
    except Exception:
        return (320.0, 200.0)
    return (
        bounds.size.width * THUMBNAIL_FRACTION,
        bounds.size.height * THUMBNAIL_FRACTION,
    )


def find_window(owner: str) -> QRect | None:
    """The largest on-screen window belonging to `owner`, or None.

    Matching is a case-insensitive substring of the owning application's name,
    so "Spotify" finds it whatever the app calls its window.
    """
    if not HAVE_QUARTZ:
        return None

    options = (
        Quartz.kCGWindowListOptionOnScreenOnly
        | Quartz.kCGWindowListExcludeDesktopElements
    )
    try:
        windows = Quartz.CGWindowListCopyWindowInfo(options, Quartz.kCGNullWindowID)
    except Exception:
        return None
    if not windows:
        return None

    needle = owner.lower()
    min_w, min_h = _minimum_size()
    best: QRect | None = None
    for window in windows:
        name = str(window.get("kCGWindowOwnerName", ""))
        if needle not in name.lower():
            continue
        if window.get("kCGWindowLayer") != NORMAL_LAYER:
            continue
        if not window.get("kCGWindowIsOnscreen"):
            continue
        if float(window.get("kCGWindowAlpha", 1.0)) < 0.5:
            continue

        bounds = window.get("kCGWindowBounds") or {}
        rect = QRect(
            int(bounds.get("X", 0)),
            int(bounds.get("Y", 0)),
            int(bounds.get("Width", 0)),
            int(bounds.get("Height", 0)),
        )
        if rect.width() < min_w or rect.height() < min_h:
            continue
        if best is None or rect.width() * rect.height() > best.width() * best.height():
            best = rect

    return best


def playback_bar_top(rect: QRect) -> int:
    """The y of the top of Spotify's now-playing bar, in screen coordinates.

    Spotify does not expose its internal layout, so this is measured from the
    bottom edge of the window: the full player's now-playing strip is about 90
    points tall, the miniplayer's controls about a third of that. Picking by
    window height rather than hard-coding one of them means he sits correctly
    whichever mode you leave it in.
    """
    bar = 90 if rect.height() > 400 else 34
    return rect.bottom() - bar
