"""Shared CSV and file-fingerprint helpers; no financial transformations."""
import csv
import hashlib
from functools import lru_cache
from pathlib import Path
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_CONFIG = PROJECT_ROOT / 'config/data_sources.toml'


@lru_cache(maxsize=4)
def _data_paths(content: bytes) -> dict[Path, Path]:
    storage = tomllib.loads(content.decode('utf-8')).get('storage', {})
    if not isinstance(storage, dict):
        raise ValueError('Invalid data storage settings')
    paths = storage.get('paths', {})
    if not isinstance(paths, dict):
        raise ValueError('Invalid data path settings')
    result = {}
    for old, new in paths.items():
        if not isinstance(new, str) or not new:
            raise ValueError('Invalid data path mapping')
        source, target = Path(old), Path(new)
        if (source.is_absolute() or target.is_absolute() or '..' in source.parts or '..' in target.parts
                or not source.parts or not target.parts or target.parts[0] != 'data'
                or not (source.parts[0] == 'outputs' and len(source.parts) > 1
                        or len(source.parts) == 1 and source.suffix == '.zip')):
            raise ValueError('Data mappings must stay inside the data directory')
        result[source] = target
    return result


def data_path(path: str | Path, *, root: str | Path | None = None) -> Path:
    """Resolve archived source locations without rewriting their source records.

    Only the explicit source paths in data_sources.toml are relocated. Missing
    or changed sources never fall back to a second copy under outputs.
    """
    base = PROJECT_ROOT if root is None else Path(root).resolve()
    candidate = (Path(path) if root is None else base / path).resolve()
    if not candidate.is_relative_to(base):
        return candidate
    relative = candidate.relative_to(base)
    mappings = _data_paths(DATA_CONFIG.read_bytes())
    for length in range(len(relative.parts), 0, -1):
        prefix = Path(*relative.parts[:length])
        if prefix in mappings:
            target = (base / mappings[prefix] / relative.relative_to(prefix)).resolve()
            if not target.is_relative_to(base / 'data'):
                raise ValueError('Data path escapes the data directory')
            return target
    return candidate


def read_csv(path):
    with data_path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write_csv(path, rows, fields=None, *, fallback_fields=None):
    """Use an explicit schema or dictionary order; retain an empty-file schema."""
    rows = list(rows)
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or (list(rows[0]) if rows else fallback_fields or []))
        writer.writeheader()
        writer.writerows(rows)


def digest(path):
    return hashlib.sha256(data_path(path).read_bytes()).hexdigest()


def display_path(path):
    """Path for shareable reports: relative to the project, never the user's home.

    Paths outside the project keep only their file or folder name.
    """
    resolved = Path(path).resolve()
    if resolved.is_relative_to(PROJECT_ROOT):
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    return resolved.name
