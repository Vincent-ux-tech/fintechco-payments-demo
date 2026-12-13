from datetime import datetime, timedelta, timezone


class FakeClock:
    """A settable clock for rate-lock tests: no sleeping, no wall time."""

    def __init__(self, start=None):
        self.now = start or datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)

    def __call__(self):
        return self.now

    def advance(self, delta: timedelta) -> None:
        self.now += delta
