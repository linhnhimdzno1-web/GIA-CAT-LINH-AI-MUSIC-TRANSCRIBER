"""PyInstaller entry point for the Qt AI Music Studio."""
import os
import sys

# PyInstaller's --windowed bootloader sets standard streams to None. Some
# model/download dependencies (notably tqdm in huggingface_hub) still write
# to stderr during first-run checkpoint downloads. Provide safe null streams
# before importing any third-party ML packages.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w", encoding="utf-8")

from gcl_transcriber.qt_app import main

if __name__ == "__main__":
    main()
