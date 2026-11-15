"""Routine commands plus backwards-compatible lookup of research commands.

Research implementations live in ``scripts/research``. Extending the package
search path keeps existing ``python -m scripts.<name>`` commands and imports
working without maintaining a duplicate wrapper for each moved file. Retired
research and collection entry points have been consolidated into the shared
tools' subcommands; see scripts/README.md for their replacements.
"""
from pathlib import Path

__path__.append(str(Path(__file__).resolve().parent / 'research'))
