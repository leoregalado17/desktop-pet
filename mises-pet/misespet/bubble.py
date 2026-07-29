"""The speech bubble.

A second always-on-top window that floats above the pet and holds a quote. It
is a separate window rather than something painted into the pet's own widget
because the pet's window is masked to its opaque pixels -- anything drawn
outside the sprite would simply be clipped away, and the bubble is by definition
outside the sprite.

It never takes focus and never takes clicks: it is a caption, and clicking where
it happens to be should hit whatever is underneath.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontDatabase, QFontMetrics, QPainter
from PySide6.QtWidgets import QApplication, QWidget

# Sampled from the sprite's own palette, so the bubble belongs to the same
# world: warm near-black on warm paper rather than pure black on white.
INK = QColor(0x16, 0x14, 0x19)
PAPER = QColor(0xF2, 0xF0, 0xE9)
FADED = QColor(0x6A, 0x66, 0x5E)

BORDER = 3
PADDING = 12
TAIL_W, TAIL_H = 16, 12
MAX_WIDTH = 340  # before the text wraps
GAP = 8  # between the tail and the top of the pet's head


class SpeechBubble(QWidget):
    """A caption above the pet, sized to whatever it is holding."""

    def __init__(self, scale: int = 3):
        super().__init__()
        self._text = ""
        self._source = ""
        self._anchor = QRect()
        # Whether the window has been ordered onto a desktop yet, and whether a
        # quote is currently up. These are not the same thing, and conflating
        # them is what put bubbles on the wrong desktop -- see `prime`.
        self._primed = False
        self._showing = False

        self._configure_window()

        base = max(12, 4 * scale)
        self._font = self._fixed_font(base)
        self._font.setWeight(QFont.Weight.Bold)
        self._source_font = self._fixed_font(max(10, base - 4))
        self._source_font.setItalic(True)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.dismiss)

    @staticmethod
    def _fixed_font(pixels: int) -> QFont:
        """A monospace face, to keep the bubble in the same register as the art.

        The families are named explicitly rather than left to the system fixed
        font, which resolves to a generic "Monospace" alias that does not exist
        on macOS and costs a font-table scan every time it is asked for.
        """
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setFamilies(["Menlo", "Monaco", "Courier New", font.family()])
        font.setPixelSize(pixels)
        return font

    def _configure_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
            # Showing a window is enough to steal focus on macOS. This says the
            # bubble can never hold it, whatever else happens.
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # A caption should never steal focus from what the user is typing into,
        # and should never swallow a click meant for the window underneath.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        always_show = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if always_show is not None:
            self.setAttribute(always_show, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    # -- layout ----------------------------------------------------------

    def _measure(self) -> tuple[QRect, QRect]:
        """Where the quote and the attribution sit, relative to the text box."""
        metrics = QFontMetrics(self._font)
        flags = int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignHCenter)
        quote = metrics.boundingRect(
            QRect(0, 0, MAX_WIDTH, 0), flags, self._text
        )
        if not self._source:
            return quote, QRect()

        source_metrics = QFontMetrics(self._source_font)
        source = source_metrics.boundingRect(
            QRect(0, 0, MAX_WIDTH, 0), flags, self._source
        )
        source.moveTop(quote.height() + 6)
        return quote, source

    def _resize_to_text(self) -> tuple[QRect, QRect]:
        quote, source = self._measure()
        width = max(quote.width(), source.width()) + 2 * (BORDER + PADDING)
        height = quote.height() + 2 * (BORDER + PADDING) + TAIL_H
        if not source.isNull():
            height += source.height() + 6
        self.resize(width, height)
        return quote, source

    def _place(self) -> None:
        """Centre the tail over the pet, then keep the whole thing on screen."""
        if self._anchor.isNull():
            return
        x = self._anchor.center().x() - self.width() // 2
        y = self._anchor.top() - self.height() - GAP

        screen = QApplication.screenAt(self._anchor.center()) or QApplication.primaryScreen()
        area = screen.availableGeometry()
        x = min(max(x, area.left() + 4), area.right() - self.width() - 4)
        # If there is no room above him -- standing at the top of the screen, or
        # perched on something near it -- put the bubble below instead.
        if y < area.top() + 4:
            y = self._anchor.bottom() + GAP
        self.move(x, y)

    # -- api -------------------------------------------------------------

    @property
    def showing(self) -> bool:
        """Whether a quote is up. Not the same as isVisible() -- see `prime`."""
        return self._showing

    def prime(self, anchor: QRect) -> None:
        """Order the window onto the pet's desktop, invisibly, once.

        macOS assigns a window to whichever Space is active at the moment it is
        *shown*. A bubble that is hidden and re-shown for every quote therefore
        lands on whatever desktop the user happens to be looking at -- so quotes
        would appear on a desktop the pet is not even on.

        Showing it exactly once, here, next to the pet at startup pins it to the
        pet's Space for good. After this it is only ever faded, never hidden,
        which is why `dismiss` sets opacity rather than calling hide().
        """
        if self._primed:
            return
        self._primed = True
        self.setWindowOpacity(0.0)
        self.resize(1, 1)
        self.move(anchor.center())
        self.show()

    def say(self, text: str, source: str, anchor: QRect, seconds: float) -> None:
        self._text = text
        self._source = source
        self._anchor = anchor
        self._resize_to_text()
        self._place()
        self._showing = True
        self.setWindowOpacity(1.0)
        self.prime(anchor)  # no-op after the first quote
        # Deliberately no raise_(): it pulls the whole application forward on
        # macOS, so every quote would yank the pet in front of whatever you were
        # working in. WindowStaysOnTopHint already keeps the bubble above normal
        # windows, which is all it needs.
        self._hide_timer.start(int(seconds * 1000))

    def follow(self, anchor: QRect) -> None:
        """Keep up with the pet while he walks and talks."""
        if not self._showing:
            return
        self._anchor = anchor
        self._place()

    def dismiss(self) -> None:
        self._hide_timer.stop()
        self._showing = False
        # Faded, not hidden: hiding would surrender its desktop assignment, and
        # the next show() would re-acquire whichever one is active then.
        self.setWindowOpacity(0.0)

    # -- painting --------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        quote, source = self._measure()
        painter = QPainter(self)
        # Hard edges everywhere: an antialiased bubble around a nearest-neighbour
        # sprite looks like two different programs sharing a screen.
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(Qt.PenStyle.NoPen)

        body = QRect(0, 0, self.width(), self.height() - TAIL_H)

        # Border first, then the paper inset into it, then a stepped tail. Drawn
        # as filled rectangles rather than a path so every edge lands on a whole
        # pixel.
        painter.fillRect(body, INK)
        painter.fillRect(body.adjusted(BORDER, BORDER, -BORDER, -BORDER), PAPER)

        tail_x = self.width() // 2 - TAIL_W // 2
        steps = TAIL_H
        for i in range(steps):
            width = max(2, TAIL_W - (TAIL_W * i) // steps)
            painter.fillRect(tail_x, body.bottom() + i, width, 1, INK)
            if i < steps - BORDER:
                painter.fillRect(tail_x, body.bottom() + i, max(0, width - BORDER), 1, PAPER)

        inner = body.adjusted(
            BORDER + PADDING, BORDER + PADDING, -(BORDER + PADDING), -(BORDER + PADDING)
        )
        flags = int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignHCenter)

        painter.setPen(INK)
        painter.setFont(self._font)
        painter.drawText(
            QRect(inner.left(), inner.top(), inner.width(), quote.height()),
            flags,
            self._text,
        )

        if self._source:
            painter.setPen(FADED)
            painter.setFont(self._source_font)
            painter.drawText(
                QRect(
                    inner.left(),
                    inner.top() + source.top(),
                    inner.width(),
                    source.height(),
                ),
                flags,
                self._source,
            )
