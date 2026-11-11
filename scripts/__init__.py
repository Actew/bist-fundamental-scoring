"""Routine commands plus backwards-compatible lookup of research commands.

Research implementations live in ``scripts/research``. Extending the package
search path keeps existing ``python -m scripts.<name>`` commands and imports
working without maintaining a duplicate wrapper for each moved file. The nine
commands consolidated in fx_tools, source_plans and borrowing_audits have been
explicitly retired; use the shared tools' subcommands instead.
"""
from pathlib import Path

__path__.append(str(Path(__file__).resolve().parent / 'research'))
