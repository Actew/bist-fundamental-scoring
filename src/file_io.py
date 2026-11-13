"""Shared CSV and file-fingerprint helpers; no financial transformations."""
import csv
import hashlib
from pathlib import Path


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields=None, *, fallback_fields=None):
    """Use an explicit schema or dictionary order; retain an empty-file schema."""
    rows = list(rows)
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or (list(rows[0]) if rows else fallback_fields or []))
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
