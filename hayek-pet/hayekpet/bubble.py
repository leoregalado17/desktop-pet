"""The speech bubble.

A separate window rather than part of the pet's own. The pet window is masked
to its opaque pixels so that clicks fall through the gaps around him, and a
bubble would have to blow that window up to several times its size and punch a
matching hole in the mask. Two windows keeps both simple, and lets the bubble
be click-through in its entirety.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QGuiApplication, QPainter, QPen, QPolygon
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QWidget

# Matched to the reference photograph's palette, so the bubble looks like it
# came off the same sheet of paper he did.
PAPER = QColor(246, 238, 214)
INK = QColor(58, 45, 33)
EDGE = QColor(42, 33, 25)

PAD_X, PAD_Y = 12, 9
TAIL_W, TAIL_H = 14, 10
RADIUS = 7
MAX_TEXT_WIDTH = 300
BORDER = 2


class SpeechBubble(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.NoDropShadowWindowHint
            # Merely showing a window is enough to take focus on macOS. This
            # says the bubble may never hold it, whatever else happens.
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # The bubble is decoration; it must never intercept a click meant for
        # whatever is underneath it.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        # Without this, every quote steals your keyboard focus. Qt's show() maps
        # to -[NSWindow makeKeyAndOrderFront:], which pulls the whole
        # application forward -- so a bubble appearing while you were typing
        # would switch you out of your editor or browser tab mid-sentence. This
        # attribute makes it -[NSWindow orderFront:] instead: visible, never
        # focused. Measured, not assumed: before this the app was frontmost for
        # 13 of 40 sampled seconds.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        always_show = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if always_show is not None:
            self.setAttribute(always_show, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # A serif suits him, and reads better than the UI font at this size.
        self._font = QFont()
        for family in ("Palatino", "Georgia", "Times New Roman"):
            candidate = QFont(family)
            if candidate.exactMatch():
                self._font = candidate
                break
        self._font.setPointSize(13)

        self._text = ""
        self._text_rect = QRect()
        self._tail_x = 0
        self._below = False

    # -- layout ----------------------------------------------------------

    def _measure(self, text: str) -> QRect:
        metrics = QFontMetrics(self._font)
        return metrics.boundingRect(
            QRect(0, 0, MAX_TEXT_WIDTH, 10_000),
            int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft),
            text,
        )

    def show_quote(self, text: str, anchor: QRect) -> None:
        """Put `text` in a bubble sitting above `anchor`."""
        self._text = text
        self._text_rect = self._measure(text)

        width = self._text_rect.width() + PAD_X * 2 + BORDER * 2
        height = self._text_rect.height() + PAD_Y * 2 + BORDER * 2 + TAIL_H
        self.resize(width, height)

        self.reposition(anchor)
        self.show()
        # Deliberately no raise_(): on macOS it pulls the whole application
        # forward, and if the pet is sitting on another Space that means the
        # system switches you to his desktop -- mid-sentence, every time he
        # quotes. WindowStaysOnTopHint already holds the bubble above normal
        # windows, which is all it actually needs.
        self.update()

    def reposition(self, anchor: QRect) -> None:
        """Follow `anchor` without re-measuring the text.

        Called every frame while he walks and talks, so it must not redo the
        word wrapping -- that is the expensive half and the text has not
        changed.
        """
        width, height = self.width(), self.height()
        screen = QGuiApplication.screenAt(anchor.center()) or QGuiApplication.primaryScreen()
        available = screen.availableGeometry()

        # Point the tail at the middle of his head, then slide the body left or
        # right to stay on screen. The tail stays put while the body moves,
        # which is why it is tracked separately rather than assumed centred.
        target_x = anchor.center().x()
        x = target_x - width // 2
        x = max(available.left() + 4, min(x, available.right() - width - 4))
        y = anchor.top() - height + 2

        # No room above him: put it below instead of letting it run off screen.
        self._below = y < available.top() + 4
        if self._below:
            y = anchor.bottom() - 2

        self._tail_x = max(RADIUS + TAIL_W, min(target_x - x, width - RADIUS - TAIL_W))
        self.move(x, y)

    # -- painting --------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        body = QRect(
            BORDER // 2,
            (TAIL_H if self._below else 0) + BORDER // 2,
            self.width() - BORDER,
            self.height() - TAIL_H - BORDER,
        )

        painter.setPen(QPen(EDGE, BORDER))
        painter.setBrush(PAPER)
        painter.drawRoundedRect(body, RADIUS, RADIUS)

        # Tail, drawn as a filled triangle with its base overlapping the body so
        # the border stroke does not cut a line across the join.
        if self._below:
            tip = QPoint(self._tail_x, 1)
            base = [
                QPoint(self._tail_x - TAIL_W // 2, TAIL_H + 1),
                QPoint(self._tail_x + TAIL_W // 2, TAIL_H + 1),
            ]
        else:
            tip = QPoint(self._tail_x, self.height() - 1)
            base = [
                QPoint(self._tail_x - TAIL_W // 2, self.height() - TAIL_H - 1),
                QPoint(self._tail_x + TAIL_W // 2, self.height() - TAIL_H - 1),
            ]
        painter.setPen(QPen(EDGE, BORDER))
        painter.setBrush(PAPER)
        painter.drawPolygon(QPolygon([base[0], tip, base[1]]))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawPolygon(
            QPolygon(
                [
                    QPoint(base[0].x() + 1, base[0].y() + (1 if self._below else -1)),
                    QPoint(base[1].x() - 1, base[1].y() + (1 if self._below else -1)),
                    QPoint(base[1].x() - 1, base[1].y() + (-2 if self._below else 2)),
                    QPoint(base[0].x() + 1, base[0].y() + (-2 if self._below else 2)),
                ]
            )
        )

        painter.setFont(self._font)
        painter.setPen(INK)
        painter.drawText(
            body.adjusted(PAD_X, PAD_Y, -PAD_X, -PAD_Y),
            int(Qt.TextFlag.TextWordWrap) | int(Qt.AlignmentFlag.AlignLeft),
            self._text,
        )
