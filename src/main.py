#!/usr/bin/env python3
"""
PDF Academic Processor - Main entry point.

This script delegates all work to the modular CLI in cli.py.
See cli.py for available tasks and options.

Backward-compatible usage:
    python src/main.py [input_directory] [output_directory]

New modular usage:
    python src/main.py rename [input_directory] [output_directory]
    python src/main.py merge  [input_directory] [output_directory]
    python src/main.py scale  [input_directory] [output_directory]
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cli import run


if __name__ == "__main__":
    run()
