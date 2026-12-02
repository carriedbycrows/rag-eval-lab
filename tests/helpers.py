"""Shared test helpers.

Tests wait only through `wait_ms`, which caps a wait at 2 seconds so tests written
first fail fast (bramblestack Engineering Foundation, CI cost discipline). A
measurement window an acceptance criterion defines calls `time.sleep` directly,
with Ruff's TID251 silenced on that line and the criterion named (AC-n), so it
is never cut.
"""

import time

WAIT_CAP_MS = 2000


class WaitCapExceeded(Exception):
    """A test asked to wait longer than the cap."""


def wait_ms(ms: int) -> None:
    """Sleep for `ms` milliseconds; anything over the cap raises at once."""
    if ms > WAIT_CAP_MS:
        raise WaitCapExceeded(f"a wait of {ms} ms is over the {WAIT_CAP_MS} ms cap")
    time.sleep(ms / 1000)
