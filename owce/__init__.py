"""Open Work Context Engine (OWCE).

A small, dependency-free Python framework that ingests data from arbitrary
external systems, normalizes it into a canonical work model, enriches it,
stores it in pluggable backends, and exposes it through read-only context
services.

The public surface is intentionally small. Most users only need:

    from owce import Engine, models

See :mod:`owce.engine` for the high-level facade and :mod:`owce.models`
for the canonical data model.
"""

from owce import models
from owce.engine import Engine
from owce.envelope import RawEvent

__all__ = ["Engine", "RawEvent", "models"]
__version__ = "0.1.0"
