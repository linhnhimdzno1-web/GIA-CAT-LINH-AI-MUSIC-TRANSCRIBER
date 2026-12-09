"""Pinned, torch-free UVR De-Echo / De-Reverb inference driver."""

from .pipeline import DeEchoDriver, MODEL_SPECS

__all__ = ["DeEchoDriver", "MODEL_SPECS"]
