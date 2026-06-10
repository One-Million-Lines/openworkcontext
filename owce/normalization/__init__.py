"""Map raw connector events into canonical work model records."""

from owce.normalization.registry import (
    Normalizer,
    NormalizationRegistry,
    default_normalizer,
)

__all__ = ["Normalizer", "NormalizationRegistry", "default_normalizer"]
