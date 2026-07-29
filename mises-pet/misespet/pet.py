"""The pet window itself: a frameless, transparent, always-on-top sprite."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .bubble import SpeechBubble
from .quotes import QuoteBook
from .sprites import LEFT, RIGHT, SpriteSet
from .states import State, StateMachine

TICK_MS = 33  # ~30 fps

WALK_SPEED = 38.0  # screen pixels per second
GRAVITY = 2200.0  # pixels per second squared, for the drop after a drag
MAX_FALL_SPEED = 1600.0

# How close the pointer has to get before he notices it, and how long he leaves
# it alone afterwards. The cooldown suppresses the whole chase rather than just
# the outburst: without it he walks straight back to the pointer and stands over
# it, and no other behaviour ever gets a turn.
CHASE_RANGE = 420.0
CHASE_STOP = 90.0
CHASE_COOLDOWN = 25.0


class DesktopPet(QWidget):
    def __init__(self, scale: int = 3, rng: random.Random | None = None):
        super().__init__()
        self._rng = rng or random.Random()
        self.sprites = SpriteSet(scale=scale)
        self.quotes = QuoteBook(rng=self._rng)
        self.machine = StateMachine(
            {state.value: self.sprites.count(state.value) for state in State},
            rng=self._rng,
        )

        self.facing = RIGHT
        self._dragging = False
        self._drag_offset = QPoint()
        self._falling = False
        self._fall_speed = 0.0
        # Sub-pixel position, so a slow walk speed still moves smoothly.
        self._x = 0.0
        self._y = 0.0
        self._last_mask_key: tuple[str, int, int] | None = None
        self._chase_cooldown = 0.0
        self.follow_cursor = True
        self.show_quotes = True

        self.bubble = SpeechBubble(scale=scale)

        # The frames carry transparent margins -- headroom for a raised hand,
        # side room for the arms to swing into. Measure how wide they are, or he
        # turns around well short of the actual screen edge.
        box = QRegion(self.sprites.frame(State.IDLE.value, 0).mask()).boundingRect()
        self._side_margin = min(box.left(), self.sprites.width - box.right() - 1)

        self._configure_window()
        self.resize(self.sprites.width, self.sprites.height)
        self._place_on_floor()
        self._apply_mask()

        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._timer.start(TICK_MS)

    # -- window setup ----------------------------------------------------

    def _configure_window(self) -> None:
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool  # keeps it off the Dock and out of Mission Control
            | Qt.WindowType.NoDropShadowWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # Appearing should not pull focus off whatever you are working in. He is
        # an accessory; he arrives quietly and waits to be clicked.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        # Without this, macOS hides Qt.Tool windows whenever the app is not the
        # active one -- which would make the pet vanish as soon as you click
        # another window.
        always_show = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if always_show is not None:
            self.setAttribute(always_show, True)
        self.setWindowTitle("Mises Pet")
        self.setMouseTracking(True)

    def _available_geometry(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _floor_y(self) -> int:
        """Top edge y that puts his feet on the bottom of the screen."""
        return self._available_geometry().bottom() - self.height() + 1

    def _walk_bounds(self) -> tuple[int, int]:
        geo = self._available_geometry()
        return geo.left(), geo.right()

    def _clamp_x(self) -> None:
        left, right = self._walk_bounds()
        low = left - self._side_margin
        high = right - self.width() + self._side_margin
        self._x = float(min(max(self._x, low), high))

    def _place_on_floor(self) -> None:
        geo = self._available_geometry()
        self._x = float(geo.center().x() - self.width() // 2)
        self._y = float(self._floor_y())
        self.move(int(self._x), int(self._y))

    # -- painting --------------------------------------------------------

    def _current_pixmap(self):
        return self.sprites.frame(
            self.machine.animation, self.machine.frame, self.facing
        )

    def _apply_mask(self) -> None:
        """Clip the window to the opaque pixels so clicks pass through the gaps."""
        key = (self.machine.animation, self.machine.frame, self.facing)
        if key == self._last_mask_key:
            return
        self._last_mask_key = key
        self.setMask(self._current_pixmap().mask())

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawPixmap(0, 0, self._current_pixmap())

    # -- speech ----------------------------------------------------------

    def _head_rect(self) -> QRect:
        """Roughly where his head is, for the bubble to point at.

        The sprite is mostly head, but the transparent margins are wide, so
        anchoring to the raw window rect would leave the bubble's tail hanging in
        empty space beside him.
        """
        return QRect(
            int(self._x) + self._side_margin,
            int(self._y),
            self.width() - 2 * self._side_margin,
            self.height() // 2,
        )

    def _speak(self) -> None:
        """Open a bubble for whatever he has just started saying."""
        if not self.show_quotes:
            return
        if self.machine.state is State.RANT:
            text, source = self.quotes.rant()
        else:
            text, source = self.quotes.lecture()
        # Leave the bubble up a moment longer than the pose, so the last word
        # does not vanish on the same frame his hand comes down.
        self.bubble.say(text, source, self._head_rect(), self.machine.remaining + 1.2)

    # -- simulation ------------------------------------------------------

    def _cursor_target(self) -> float | None:
        """The pointer's x, if it is close enough for him to bother."""
        if not self.follow_cursor or self._chase_cooldown > 0.0:
            return None
        centre = self._x + self.width() / 2.0
        pointer = float(QCursor.pos().x())
        return pointer if abs(pointer - centre) <= CHASE_RANGE else None

    def _tick(self) -> None:
        dt = TICK_MS / 1000.0
        self._chase_cooldown = max(0.0, self._chase_cooldown - dt)

        if self._dragging:
            # Frozen mid-air while held; the animation keeps ticking so he still
            # blinks.
            if self.machine.tick(dt):
                self._refresh()
            return

        if self._falling:
            self._fall_speed = min(self._fall_speed + GRAVITY * dt, MAX_FALL_SPEED)
            self._y += self._fall_speed * dt
            floor = self._floor_y()
            if self._y >= floor:
                self._y = float(floor)
                self._falling = False
                self._fall_speed = 0.0
                self.machine.release()
                # Being picked up and dropped is exactly the sort of thing he
                # would have opinions about.
                self.machine.enter(State.RANT)
            self.move(int(self._x), int(self._y))

        changed = self.machine.tick(dt)

        if self.machine.state is State.WALK and not self._falling:
            changed = self._walk(dt) or changed

        # A new speaking state opens a bubble; anything else closes it.
        if self.machine.state.speaks:
            if self.machine.just_entered:
                self._speak()
            self.bubble.follow(self._head_rect())
        elif self.bubble.showing:
            self.bubble.dismiss()

        if changed:
            self._refresh()

    def _walk(self, dt: float) -> bool:
        left, right = self._walk_bounds()
        centre = self._x + self.width() / 2.0

        target = self._cursor_target()
        if target is not None:
            if abs(target - centre) <= CHASE_STOP:
                # Caught up with it. Turn on it and say the obvious thing.
                self.facing = RIGHT if target >= centre else LEFT
                self._chase_cooldown = CHASE_COOLDOWN
                self.machine.enter(State.RANT)
                return True
            self.facing = RIGHT if target > centre else LEFT

        self._x += WALK_SPEED * dt * self.facing

        turned = False
        if self._x + self._side_margin <= left:
            self._x = float(left - self._side_margin)
            self.facing = RIGHT
            turned = True
        elif self._x + self.width() - self._side_margin >= right:
            self._x = float(right - self.width() + self._side_margin)
            self.facing = LEFT
            turned = True

        self.move(int(self._x), int(self._y))
        return turned

    def _refresh(self) -> None:
        self._apply_mask()
        self.update()

    # -- interaction -----------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self._falling = False
            self._fall_speed = 0.0
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            self.bubble.dismiss()
            # Hold an idle pose while carried rather than walking in mid-air.
            self.machine.enter(State.IDLE, hold=True)
            self._refresh()
            event.accept()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._dragging:
            top_left = event.globalPosition().toPoint() - self._drag_offset
            self._x = float(top_left.x())
            self._y = float(top_left.y())
            self.move(top_left)
            event.accept()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self._dragging:
            self._dragging = False
            self._clamp_x()
            if self._y < self._floor_y():
                self._falling = True
                self._fall_speed = 0.0
            else:
                self._y = float(self._floor_y())
                self.machine.release()
            self.move(int(self._x), int(self._y))
            event.accept()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self._force(State.TALK)
            event.accept()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)

        say = QAction("Say Something", self)
        say.triggered.connect(lambda: self._force(State.TALK))
        menu.addAction(say)

        rant = QAction("Denounce the Socialists", self)
        rant.triggered.connect(lambda: self._force(State.RANT))
        menu.addAction(rant)

        walk = QAction("Take a Walk", self)
        walk.triggered.connect(lambda: self._force(State.WALK))
        menu.addAction(walk)

        if self.machine.state is State.SLEEP:
            wake = QAction("Wake Up", self)
            wake.triggered.connect(lambda: self._force(State.IDLE))
            menu.addAction(wake)
        else:
            nap = QAction("Take a Nap", self)
            nap.triggered.connect(lambda: self._force(State.SLEEP))
            menu.addAction(nap)

        menu.addSeparator()

        quotes = QAction("Show Quotes", self)
        quotes.setCheckable(True)
        quotes.setChecked(self.show_quotes)
        quotes.toggled.connect(self._set_show_quotes)
        menu.addAction(quotes)

        chase = QAction("Chase the Cursor", self)
        chase.setCheckable(True)
        chase.setChecked(self.follow_cursor)
        chase.toggled.connect(self._set_follow_cursor)
        menu.addAction(chase)

        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)

        menu.exec(event.globalPos())
        event.accept()

    def _force(self, state: State) -> None:
        self.machine.enter(state)
        if state.speaks:
            self._speak()
        else:
            self.bubble.dismiss()
        self._refresh()

    def _set_follow_cursor(self, on: bool) -> None:
        self.follow_cursor = on
        self._chase_cooldown = 0.0

    def _set_show_quotes(self, on: bool) -> None:
        self.show_quotes = on
        if not on:
            self.bubble.dismiss()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # Pin the bubble to the desktop the pet has just appeared on, while they
        # are guaranteed to be the same one. Waiting until his first quote would
        # mean pinning it to whichever desktop the user had wandered off to.
        self.bubble.prime(self._head_rect())

    def closeEvent(self, event) -> None:  # noqa: N802
        self.bubble.close()
        super().closeEvent(event)
