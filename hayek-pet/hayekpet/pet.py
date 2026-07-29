"""The pet window itself: a frameless, transparent, always-on-top sprite."""

from __future__ import annotations

import random

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .bubble import SpeechBubble
from .quotes import QuotePicker, reading_seconds
from .sprites import LEFT, RIGHT, SpriteSet
from .states import State, StateMachine

TICK_MS = 33  # ~30 fps

WALK_SPEED = 34.0  # screen pixels per second; he is not in a hurry
GRAVITY = 2200.0  # pixels per second squared, for the drop after a drag
MAX_FALL_SPEED = 1600.0


class DesktopPet(QWidget):
    def __init__(self, scale: int = 4, rng: random.Random | None = None):
        super().__init__()
        self._rng = rng or random.Random()
        self.sprites = SpriteSet(scale=scale)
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

        self.quotes_enabled = True
        self._quotes = QuotePicker(rng=self._rng)
        self._bubble = SpeechBubble()
        self._speaking = False

        # The frames carry transparent margins -- headroom for a raised arm and
        # the Zs, side room for the arms to swing. Measure how wide they are, or
        # he turns around well short of the actual screen edge.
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
        # He is scenery, not an application you switch to. See the same
        # attribute in bubble.py for what happens without it.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        # Without this, macOS hides Qt.Tool windows whenever the app is not the
        # active one -- which would make the pet vanish as soon as you click
        # another window.
        always_show = getattr(Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None)
        if always_show is not None:
            self.setAttribute(always_show, True)
        self.setWindowTitle("Hayek Pet")
        self.setMouseTracking(True)

    def _available_geometry(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _floor_y(self) -> int:
        """Top edge y that puts his shoes on the bottom of the screen."""
        return self._available_geometry().bottom() - self.height() + 1

    def _clamp_x(self) -> None:
        geo = self._available_geometry()
        low = geo.left() - self._side_margin
        high = geo.right() - self.width() + self._side_margin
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

    # -- speaking --------------------------------------------------------

    def say_something(self) -> None:
        """Enter the talking state with a fresh quote, sized to its length."""
        if not self.quotes_enabled:
            self.machine.enter(State.TALK)
            return
        quote = self._quotes.next()
        seconds = reading_seconds(quote)
        self.machine.enter(State.TALK, seconds=seconds)
        self._bubble.show_quote(quote, self.frameGeometry())
        self._speaking = True

    def _sync_bubble(self) -> None:
        """Keep the bubble over his head, and take it away when he stops."""
        if self.machine.state is not State.TALK:
            if self._speaking:
                self._bubble.hide()
                self._speaking = False
            return
        if self._speaking:
            self._bubble.reposition(self.frameGeometry())

    # -- simulation ------------------------------------------------------

    def _tick(self) -> None:
        dt = TICK_MS / 1000.0

        if self._dragging:
            # Frozen mid-air while held; the animation keeps ticking so he
            # still blinks.
            if self.machine.tick(dt):
                self._refresh()
            self._sync_bubble()
            return

        was_talking = self.machine.state is State.TALK

        if self._falling:
            self._fall_speed = min(self._fall_speed + GRAVITY * dt, MAX_FALL_SPEED)
            self._y += self._fall_speed * dt
            floor = self._floor_y()
            if self._y >= floor:
                self._y = float(floor)
                self._falling = False
                self._fall_speed = 0.0
                self.machine.release()
            self.move(int(self._x), int(self._y))

        changed = self.machine.tick(dt)

        # The state machine may have wandered into TALK on its own. Give it a
        # quote, or he mouths silently.
        if self.machine.state is State.TALK and not was_talking and not self._speaking:
            self.say_something()
            changed = True

        if self.machine.state is State.WALK and not self._falling:
            changed = self._walk(dt) or changed

        self._sync_bubble()

        if changed:
            self._refresh()

    def _walk(self, dt: float) -> bool:
        geo = self._available_geometry()
        self._x += WALK_SPEED * dt * self.facing

        turned = False
        if self._x + self._side_margin <= geo.left():
            self._x = float(geo.left() - self._side_margin)
            self.facing = RIGHT
            turned = True
        elif self._x + self.width() - self._side_margin >= geo.right():
            self._x = float(geo.right() - self.width() + self._side_margin)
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
            # Hold an idle pose while carried rather than walking in mid-air.
            self.machine.enter(State.IDLE, hold=True)
            self._bubble.hide()
            self._speaking = False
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
            self.say_something()
            self._refresh()
            event.accept()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)

        speak = QAction("Say Something", self)
        speak.triggered.connect(self.say_something)
        menu.addAction(speak)

        if self.machine.state is State.SLEEP:
            wake = QAction("Wake Up", self)
            wake.triggered.connect(lambda: self.machine.enter(State.IDLE))
            menu.addAction(wake)
        else:
            nap = QAction("Take a Nap", self)
            nap.triggered.connect(lambda: self.machine.enter(State.SLEEP))
            menu.addAction(nap)

        walk = QAction("Go for a Walk", self)
        walk.triggered.connect(lambda: self.machine.enter(State.WALK))
        menu.addAction(walk)

        menu.addSeparator()

        quotes = QAction("Quotes", self)
        quotes.setCheckable(True)
        quotes.setChecked(self.quotes_enabled)
        quotes.toggled.connect(self._set_quotes_enabled)
        menu.addAction(quotes)

        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)

        menu.exec(event.globalPos())
        event.accept()

    def _set_quotes_enabled(self, enabled: bool) -> None:
        self.quotes_enabled = enabled
        if not enabled:
            self._bubble.hide()
            self._speaking = False

    def closeEvent(self, event) -> None:  # noqa: N802
        self._bubble.close()
        super().closeEvent(event)
