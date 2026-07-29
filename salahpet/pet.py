"""The pet window itself: a frameless, transparent, always-on-top sprite."""

from __future__ import annotations

import math
import random

from PySide6.QtCore import QPoint, QRect, Qt, QTimer
from PySide6.QtGui import QAction, QCursor, QGuiApplication, QPainter, QRegion
from PySide6.QtWidgets import QApplication, QMenu, QWidget

from .cursor import button_held, pointer, warp
from .perch import HAVE_QUARTZ, find_window, playback_bar_top
from .sprites import LEFT, RIGHT, SpriteSet
from .states import Costume, State, StateMachine, animation_name

TICK_MS = 33  # ~30 fps

WALK_SPEED = 42.0  # screen pixels per second
GRAVITY = 2200.0  # pixels per second squared, for the drop after a drag
MAX_FALL_SPEED = 1600.0

# The window he likes to stand on, and how often to go looking for it.
# CGWindowList walks every window on the system, so this is nowhere near the
# 30 fps the rest of the loop runs at.
PERCH_OWNER = "Spotify"
PERCH_POLL_SECONDS = 0.7

CHASE_RANGE = 420.0  # how far away he notices the pointer
CHASE_STOP = 70.0  # close enough to take a shot at it
CHASE_COOLDOWN = 5.0  # seconds before he will shoot at the pointer again

# The boot connecting with the pointer. Roughly two inches on a typical Mac
# display, thrown in a short arc rather than teleported, so it reads as a kick.
KICK_DISTANCE = 190.0
KICK_LIFT = 60.0
KICK_SECONDS = 0.30
KICK_FRAME = 2  # the frame of the shoot animation where his boot makes contact
# If the pointer ends up this far from where the arc put it, the user has taken
# hold of the mouse and the kick gets out of the way.
KICK_YIELD = 45.0


class DesktopPet(QWidget):
    def __init__(self, scale: int = 6, rng: random.Random | None = None):
        super().__init__()
        self._rng = rng or random.Random()
        self.sprites = SpriteSet(scale=scale)
        self.machine = StateMachine(
            {
                animation_name(costume, state): self.sprites.count(
                    animation_name(costume, state)
                )
                for costume in Costume
                for state in State
            },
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
        # Where he is standing, when it is not the bottom of the screen.
        self._perch: QRect | None = None
        self._perch_countdown = 0.0
        self._chase_cooldown = 0.0
        self.follow_cursor = True
        self.use_perch = True
        # The cursor kick, mid-flight.
        self.kick_cursor = True
        self._kick_armed = False
        self._kick_left = 0.0
        self._kick_from = (0.0, 0.0)
        self._kick_to = (0.0, 0.0)
        self._kick_put = None
        # The frames carry transparent margins -- headroom for the trophy he
        # lifts, side room for the ball he kicks. Measure how wide they are, or
        # he turns around well short of the actual screen edge.
        box = QRegion(
            self.sprites.frame(animation_name(Costume.KIT, State.IDLE), 0).mask()
        ).boundingRect()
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
        # Without this, macOS hides Qt.Tool windows whenever the app is not the
        # active one -- which would make the pet vanish as soon as you click
        # another window.
        always_show = getattr(
            Qt.WidgetAttribute, "WA_MacAlwaysShowToolWindow", None
        )
        if always_show is not None:
            self.setAttribute(always_show, True)
        self.setWindowTitle("Salah Pet")
        self.setMouseTracking(True)

    def _available_geometry(self):
        screen = self.screen() or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _floor_y(self) -> int:
        """Top edge y that puts his boots on whatever he is standing on."""
        if self._perch is not None:
            return playback_bar_top(self._perch) - self.height() + 1
        return self._available_geometry().bottom() - self.height() + 1

    def _walk_bounds(self) -> tuple[int, int]:
        """The left and right limits of his current floor."""
        if self._perch is not None:
            return self._perch.left(), self._perch.right()
        geo = self._available_geometry()
        return geo.left(), geo.right()

    def _refresh_perch(self, dt: float) -> None:
        """Look for the window he likes to stand on, occasionally."""
        self._perch_countdown -= dt
        if self._perch_countdown > 0.0:
            return
        self._perch_countdown = PERCH_POLL_SECONDS

        found = find_window(PERCH_OWNER) if self.use_perch else None
        if found == self._perch:
            return
        self._perch = found
        # The ground just moved. Step up onto it, or fall off it.
        if not self._dragging:
            floor = self._floor_y()
            if self._y < floor - 0.5:
                self._falling = True
            elif self._y > floor:
                self._y = float(floor)
                self._falling = False
                self._fall_speed = 0.0
            self._clamp_x()
            self.move(int(self._x), int(self._y))

    def _clamp_x(self) -> None:
        """Keep him on his floor, or centred on it if it is narrower than he is."""
        left, right = self._walk_bounds()
        low = left - self._side_margin
        high = right - self.width() + self._side_margin
        if high < low:  # perched on something narrower than he is
            self._x = float((left + right - self.width()) // 2)
        else:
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

    # -- simulation ------------------------------------------------------

    def _cursor_target(self) -> float | None:
        """The pointer's x, if it is close enough for him to bother.

        The cooldown suppresses the whole chase, not just the shot. Without
        that he walks straight back to the pointer and stands over it, and no
        other behaviour ever gets a turn.
        """
        if not self.follow_cursor or self._chase_cooldown > 0.0:
            return None
        centre = self._x + self.width() / 2.0
        pointer = float(QCursor.pos().x())
        return pointer if abs(pointer - centre) <= CHASE_RANGE else None

    def _start_cursor_kick(self) -> None:
        """Send the pointer flying, in whichever direction he is facing."""
        if not self.kick_cursor:
            return
        here = pointer()
        if here is None or button_held():
            return
        self._kick_from = here
        self._kick_to = (here[0] + KICK_DISTANCE * self.facing, here[1])
        self._kick_left = KICK_SECONDS
        self._kick_put = here

    def _advance_cursor_kick(self, dt: float) -> None:
        if self._kick_left <= 0.0:
            return

        # If the pointer is not where the last frame left it, the user has hold
        # of the mouse. Their input wins.
        actual = pointer()
        if actual is not None and self._kick_put is not None:
            drift = abs(actual[0] - self._kick_put[0]) + abs(actual[1] - self._kick_put[1])
            if drift > KICK_YIELD:
                self._kick_left = 0.0
                self._kick_put = None
                return

        self._kick_left -= dt
        done = min(1.0, 1.0 - max(0.0, self._kick_left) / KICK_SECONDS)
        ease = 1.0 - (1.0 - done) ** 2  # quick off the boot, then slowing
        (x0, y0), (x1, y1) = self._kick_from, self._kick_to
        x = x0 + (x1 - x0) * ease
        y = y0 + (y1 - y0) * ease - KICK_LIFT * math.sin(math.pi * ease)
        warp(x, y)
        self._kick_put = (x, y)
        if self._kick_left <= 0.0:
            self._kick_put = None

    def _tick(self) -> None:
        dt = TICK_MS / 1000.0
        self._chase_cooldown = max(0.0, self._chase_cooldown - dt)
        self._refresh_perch(dt)
        self._advance_cursor_kick(dt)

        # Fire the kick on the frame where his boot actually connects.
        if self._kick_armed and self.machine.state is State.SHOOT:
            if self.machine.frame >= KICK_FRAME:
                self._kick_armed = False
                self._start_cursor_kick()
        elif self.machine.state is not State.SHOOT:
            self._kick_armed = False

        if self._dragging:
            # Frozen mid-air while held; the animation keeps ticking so he
            # still blinks.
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
                # Stick the landing with a celebration.
                self.machine.enter(State.CELEBRATE)
            self.move(int(self._x), int(self._y))

        changed = self.machine.tick(dt)

        if self.machine.state is State.WALK and not self._falling:
            changed = self._walk(dt) or changed

        if changed:
            self._refresh()

    def _walk(self, dt: float) -> bool:
        left, right = self._walk_bounds()
        centre = self._x + self.width() / 2.0

        target = self._cursor_target()
        if target is not None:
            if abs(target - centre) <= CHASE_STOP:
                # Caught up with it. Line up and boot the ball at the pointer,
                # but not on every single tick.
                self.facing = RIGHT if target >= centre else LEFT
                if self._chase_cooldown <= 0.0:
                    self._chase_cooldown = CHASE_COOLDOWN
                    self.machine.enter(State.SHOOT)
                    self._kick_armed = True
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
            self.machine.enter(State.CELEBRATE)
            self._refresh()
            event.accept()

    def contextMenuEvent(self, event) -> None:  # noqa: N802
        menu = QMenu(self)

        if self.machine.state is State.SLEEP:
            wake = QAction("Wake Up", self)
            wake.triggered.connect(lambda: self._force(State.IDLE))
            menu.addAction(wake)
        else:
            nap = QAction("Take a Nap", self)
            nap.triggered.connect(lambda: self._force(State.SLEEP))
            menu.addAction(nap)

        for label, state in (
            ("Celebrate", State.CELEBRATE),
            ("Lift the Trophy", State.TROPHY),
            ("Take a Shot", State.SHOOT),
        ):
            action = QAction(label, self)
            action.triggered.connect(lambda _=False, s=state: self._force(s))
            menu.addAction(action)

        menu.addSeparator()
        becoming = self.machine.costume.other
        label = (
            "Become the Pharaoh" if becoming is Costume.PHARAOH else "Back to the Kit"
        )
        transform = QAction(label, self)
        transform.triggered.connect(lambda: self._force(State.TRANSFORM))
        menu.addAction(transform)

        menu.addSeparator()
        chase = QAction("Chase the Cursor", self)
        chase.setCheckable(True)
        chase.setChecked(self.follow_cursor)
        chase.toggled.connect(self._set_follow_cursor)
        menu.addAction(chase)

        kick = QAction("Kick the Cursor", self)
        kick.setCheckable(True)
        kick.setChecked(self.kick_cursor)
        kick.setEnabled(HAVE_QUARTZ and self.follow_cursor)
        kick.toggled.connect(self._set_kick_cursor)
        menu.addAction(kick)

        perch = QAction(f"Sit on {PERCH_OWNER}", self)
        perch.setCheckable(True)
        perch.setChecked(self.use_perch)
        perch.setEnabled(HAVE_QUARTZ)
        if not HAVE_QUARTZ:
            perch.setToolTip("Needs pyobjc-framework-Quartz")
        perch.toggled.connect(self._set_use_perch)
        menu.addAction(perch)

        menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(QApplication.quit)
        menu.addAction(quit_action)

        menu.exec(event.globalPos())
        event.accept()

    def _force(self, state: State) -> None:
        self.machine.enter(state)
        self._refresh()

    def _set_follow_cursor(self, on: bool) -> None:
        self.follow_cursor = on
        self._chase_cooldown = 0.0

    def _set_kick_cursor(self, on: bool) -> None:
        self.kick_cursor = on
        if not on:
            self._kick_left = 0.0  # drop any kick already in flight
            self._kick_put = None

    def _set_use_perch(self, on: bool) -> None:
        self.use_perch = on
        self._perch_countdown = 0.0  # re-check immediately rather than in 0.7s
