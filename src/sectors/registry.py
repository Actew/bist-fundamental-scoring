"""Company registration is independent of explicit, fixed selection universes."""
from dataclasses import dataclass
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import tomllib
from types import MappingProxyType
from typing import Mapping
from urllib.parse import urlparse

DEFAULT_COMPANY_REGISTRY_PATH = Path(__file__).resolve().parents[2] / 'config/company_registry.toml'


class CompanyRegistryValidationError(ValueError):
    """Invalid identity, review state or explicit universe membership."""


def normalize_company_code(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Z][A-Z0-9]{1,9}', value.strip().upper()):
        raise CompanyRegistryValidationError('Invalid canonical company code')
    return value.strip().upper()


@dataclass(frozen=True)
class RegisteredCompany:
    company_code: str
    company_name: str
    status: str
    source_name: str
    source_url: str


@dataclass(frozen=True)
class CompanyUniverse:
    id: str
    name: str
    snapshot_date: date
    company_codes: tuple[str, ...]
    source_name: str
    source_url: str


@dataclass(frozen=True)
class CompanyRegistry:
    version: str
    default_universe: str
    companies: Mapping[str, RegisteredCompany]
    universes: Mapping[str, CompanyUniverse]
    source_path: Path
    source_sha256: str

    def company(self, code):
        ticker = normalize_company_code(code)
        if ticker not in self.companies:
            raise CompanyRegistryValidationError('Company is not registered: ' + ticker)
        return self.companies[ticker]

    def require_active(self, codes):
        selected = tuple(normalize_company_code(code) for code in codes)
        if not selected or len(set(selected)) != len(selected):
            raise CompanyRegistryValidationError('Nonempty unique company selection required')
        for code in selected:
            if self.company(code).status != 'active':
                raise CompanyRegistryValidationError('Company registration is pending review: ' + code)
        return tuple(sorted(selected))

    def universe(self, universe_id=None):
        key = self.default_universe if universe_id is None else universe_id
        if key not in self.universes:
            raise CompanyRegistryValidationError('Unknown selection universe: ' + str(key))
        return self.universes[key]

    def selection_fingerprint(self, codes, *, universe_id=None):
        """Unrelated new registrations must not invalidate a saved fixed universe."""
        selected = self.require_active(codes)
        payload = dict(companies=[vars(self.company(c)) for c in selected])
        if universe_id is not None:
            universe = self.universe(universe_id)
            payload['universe'] = vars(universe)
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                         default=str).encode('utf-8')).hexdigest()


def load_company_registry(path=DEFAULT_COMPANY_REGISTRY_PATH):
    path = Path(path).resolve()
    content = path.read_bytes()
    data = tomllib.loads(content.decode('utf-8'))
    if (type(data.get('schema_version')) is not int or data['schema_version'] != 1
            or set(data) != {'schema_version', 'registry', 'companies', 'universes'}
            or not isinstance(data['registry'], dict)
            or set(data['registry']) != {'version', 'default_universe'}
            or not isinstance(data['companies'], list) or not isinstance(data['universes'], dict)):
        raise CompanyRegistryValidationError('Unknown or missing company registry setting')

    def text(row, key):
        value = row.get(key)
        if not isinstance(value, str) or not value.strip():
            raise CompanyRegistryValidationError('Nonempty text required: ' + key)
        return value.strip()

    def source(row, *, required):
        name, url = row.get('source_name', ''), row.get('source_url', '')
        if not isinstance(name, str) or not isinstance(url, str):
            raise CompanyRegistryValidationError('Source fields must be text')
        if required and (not name.strip() or not url.strip()):
            raise CompanyRegistryValidationError('Active registration/universe needs a source')
        parsed = urlparse(url)
        if url and (parsed.scheme not in {'https', 'http'} or not parsed.netloc):
            raise CompanyRegistryValidationError('Invalid source URL')
        return name.strip(), url.strip()

    companies = {}
    for row in data['companies']:
        if not isinstance(row, dict) or set(row) != {'company_code', 'company_name', 'status', 'source_name', 'source_url'}:
            raise CompanyRegistryValidationError('Unknown or missing company field')
        code = normalize_company_code(row['company_code'])
        if code in companies:
            raise CompanyRegistryValidationError('Duplicate canonical company: ' + code)
        status = text(row, 'status')
        if status not in {'active', 'pending_review'}:
            raise CompanyRegistryValidationError('Unknown registration status')
        name, url = source(row, required=status == 'active')
        companies[code] = RegisteredCompany(code, text(row, 'company_name'), status, name, url)
    if not companies:
        raise CompanyRegistryValidationError('Empty company registry')
    universes = {}
    for key, row in data['universes'].items():
        if (not re.fullmatch(r'[a-z][a-z0-9_]{0,79}', key) or not isinstance(row, dict)
                or set(row) != {'name', 'kind', 'snapshot_date', 'expected_company_count',
                                'company_codes', 'source_name', 'source_url'}
                or row['kind'] != 'fixed_snapshot'):
            raise CompanyRegistryValidationError('Invalid explicit selection universe')
        codes = row['company_codes']
        expected = row['expected_company_count']
        if not isinstance(codes, list) or type(expected) is not int or expected <= 0:
            raise CompanyRegistryValidationError('Invalid universe company count')
        normalized = tuple(normalize_company_code(c) for c in codes)
        if len(normalized) != expected or len(set(normalized)) != expected:
            raise CompanyRegistryValidationError('Duplicate or missing universe members')
        for code in normalized:
            if code not in companies or companies[code].status != 'active':
                raise CompanyRegistryValidationError('Universe member must be actively registered: ' + code)
        try:
            snapshot = date.fromisoformat(text(row, 'snapshot_date'))
        except ValueError as error:
            raise CompanyRegistryValidationError('Universe snapshot_date must be an ISO date') from error
        source_name, source_url = source(row, required=True)
        universes[key] = CompanyUniverse(key, text(row, 'name'), snapshot, tuple(sorted(normalized)), source_name, source_url)
    default = text(data['registry'], 'default_universe')
    if default not in universes:
        raise CompanyRegistryValidationError('Default universe is missing')
    return CompanyRegistry(text(data['registry'], 'version'), default, MappingProxyType(companies),
                           MappingProxyType(universes), path, hashlib.sha256(content).hexdigest())
