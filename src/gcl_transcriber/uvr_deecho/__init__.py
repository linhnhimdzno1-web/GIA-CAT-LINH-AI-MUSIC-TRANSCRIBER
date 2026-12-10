"""Pinned, torch-free UVR De-Echo / De-Reverb inference driver."""

from .pipeline import MODEL_SPECS, DeEchoDriver

__all__ = ["MODEL_SPECS", "DeEchoDriver"]
