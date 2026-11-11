"""Source collection, historical investigations and specialist audits.

These commands remain available; moving them does not resume an investigation
or authorize a download. Run from the project root with ``python -m``.
"""
import argparse
import csv
import sys
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def run_tool(commands, *, argv=None, passthrough=()):
    """Require a task; help never starts a review or download."""
    parser = argparse.ArgumentParser(description='Ortak araştırma ve denetim aracı')
    parser.add_argument('task', choices=tuple(commands))
    tokens = list(sys.argv[1:] if argv is None else argv)
    if tokens and tokens[0] in passthrough:
        args = parser.parse_args(tokens[:1])
        commands[args.task](tokens[1:])
    else:
        args = parser.parse_args(tokens)
        commands[args.task]()
