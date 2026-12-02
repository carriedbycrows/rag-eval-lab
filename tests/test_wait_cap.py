"""The wait cap: tests wait at most 2 seconds, so expected failures fail fast."""

import pytest
from helpers import WAIT_CAP_MS, WaitCapExceeded, wait_ms


def test_a_wait_over_the_cap_raises_its_own_exception() -> None:
    with pytest.raises(WaitCapExceeded):
        wait_ms(WAIT_CAP_MS + 1)


def test_a_short_wait_returns() -> None:
    wait_ms(1)
