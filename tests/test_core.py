"""Tests standard target features using the built-in SDK tests library."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from hotglue_singer_sdk.testing import get_standard_target_tests

from target_ottimate.target import TargetOttimate

SAMPLE_CONFIG: dict[str, Any] = {"client_id": "x", "client_secret": "x", "api_key": "x"}


@pytest.mark.parametrize(
    "test_func", get_standard_target_tests(TargetOttimate, config=SAMPLE_CONFIG)
)
def test_standard(test_func: Callable[[], None]) -> None:
    """Run built-in SDK target tests."""
    test_func()
