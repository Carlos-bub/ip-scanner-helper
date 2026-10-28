"""Local fixed-delay scheduling policy, independent of Qt and network I/O."""

import time

from ip_scanner_helper.domain.scheduling import validate_interval


class RecurringSchedule:
    """No backlog: busy slots and clock discontinuities wait a full interval.

    The caller polls every second. A gap over five seconds is treated as a
    suspension/event-loop stall, even on systems whose monotonic clock stops
    during sleep. Wall-clock changes also rebase the deadline. Only a matching
    completion can rearm a running schedule.
    """

    def __init__(self, *, monotonic=time.monotonic, wall_clock=time.time):
        self.monotonic = monotonic
        self.wall_clock = wall_clock
        self.phase = "off"
        self.interval = 0
        self.deadline = None
        self.session = None
        self._last_mono = self.monotonic()
        self._last_wall = self.wall_clock()

    @property
    def active(self):
        return self.phase in ("armed", "checking", "running")

    @property
    def remaining(self):
        return max(0, self.deadline - self.monotonic()) if self.deadline is not None else None

    def arm(self, minutes):
        validate_interval(minutes)
        if not minutes:
            raise ValueError("Escolha um intervalo antes de ativar a agenda.")
        self.interval = minutes * 60
        self.session = None
        self.rearm()

    def rearm(self):
        self._last_mono, self._last_wall = self.monotonic(), self.wall_clock()
        self.phase, self.deadline = "armed", self._last_mono + self.interval

    def tick(self, *, busy=False):
        now, wall = self.monotonic(), self.wall_clock()
        gap, wall_gap = now - self._last_mono, wall - self._last_wall
        self._last_mono, self._last_wall = now, wall
        if not self.active:
            return None
        if self.phase != "running" and (gap < 0 or gap > 5 or abs(wall_gap - gap) > 5):
            self.rearm()
            return "rebase"
        if self.phase != "armed" or now < self.deadline:
            return None
        if busy:
            self.rearm()
            return "busy"
        self.phase, self.deadline = "checking", None
        return "due"

    def started(self, session):
        if self.phase != "checking":
            raise RuntimeError("A agenda não está aguardando uma varredura.")
        self.phase, self.session = "running", session

    def finished(self, session):
        if self.phase == "running" and session == self.session:
            self.session = None
            self.rearm()
            return True
        return False

    def stop(self, *, paused=False):
        self.phase = "paused" if paused else "off"
        self.deadline = self.session = None
