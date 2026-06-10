"""Shared pytest fixtures."""

import pytest

from owce import Engine
from owce.permissions.policy import Identity


@pytest.fixture
def engine() -> Engine:
    e = Engine()
    yield e
    e.close()


@pytest.fixture
def identity() -> Identity:
    return Identity(user_id="u1", tenant_id="t1")
