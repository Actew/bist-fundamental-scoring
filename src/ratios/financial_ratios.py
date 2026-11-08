from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Callable, Mapping

from src.ratios.metrics import MetricSnapshot, MetricValue
from src.ratios.results import RatioResult, RatioStatus
from src.sectors import SectorCatalog, load_sector_catalog


@dataclass(frozen=True)
class _FormulaOutcome:
    value: Decimal | None
    reason: str
    flags: tuple[str, ...] = ()


Formula = Callable[[Mapping[str, Decimal]], _FormulaOutcome]


def _invalid(reason: str, *flags: str) -> _FormulaOutcome:
    return _FormulaOutcome(value=None, reason=reason, flags=tuple(flags))


def _return_on_equity(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["AVERAGE_OWNER_EQUITY"]
    if denominator <= 0:
        return _invalid("Ortalama özkaynak sıfır veya negatif")
    return _FormulaOutcome(values["NET_INCOME_TTM"] / denominator, "Hesaplandı")


def _return_on_assets(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["AVERAGE_TOTAL_ASSETS"]
    if denominator <= 0:
        return _invalid("Ortalama toplam varlıklar sıfır veya negatif")
    return _FormulaOutcome(values["NET_INCOME_TTM"] / denominator, "Hesaplandı")


def _net_profit_margin(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["REVENUE_TTM"]
    if denominator <= 0:
        return _invalid("TTM hasılat sıfır veya negatif")
    return _FormulaOutcome(values["NET_INCOME_TTM"] / denominator, "Hesaplandı")


def _revenue_growth(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["REVENUE_YTD_PRIOR"]
    if denominator <= 0:
        return _invalid("Önceki aynı dönem hasılat sıfır veya negatif")
    return _FormulaOutcome(values["REVENUE_YTD"] / denominator - Decimal(1), "Aynı rapordaki kümülatif dönemler karşılaştırıldı")


def _net_income_growth(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    current = values["NET_INCOME_YTD"]
    denominator = values["NET_INCOME_YTD_PRIOR"]
    if denominator <= 0:
        flags = ("TURNAROUND",) if denominator < 0 < current else ()
        return _invalid(
            "Önceki aynı dönem net kâr sıfır veya negatif",
            *flags,
        )
    return _FormulaOutcome(current / denominator - Decimal(1), "Hesaplandı")


def _current_ratio(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["CURRENT_LIABILITIES"]
    if denominator <= 0:
        return _invalid("Kısa vadeli yükümlülükler sıfır veya negatif")
    return _FormulaOutcome(values["CURRENT_ASSETS"] / denominator, "Hesaplandı")


def _debt_to_equity(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["OWNER_EQUITY"]
    if denominator <= 0:
        return _invalid("Özkaynak sıfır veya negatif")
    return _FormulaOutcome(values["GROSS_FINANCIAL_DEBT"] / denominator, "Hesaplandı")


def _net_debt_to_ebitda(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["EBITDA_TTM"]
    if denominator <= 0:
        return _invalid("TTM FAVÖK sıfır veya negatif")
    return _FormulaOutcome(values["NET_DEBT"] / denominator, "Hesaplandı")


def _cfo_to_net_income(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    denominator = values["NET_INCOME_TTM"]
    if denominator <= 0:
        return _invalid("TTM net kâr sıfır veya negatif")
    return _FormulaOutcome(values["CFO_TTM"] / denominator, "Hesaplandı")


def _price_to_earnings(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    market_cap = values["MARKET_CAP"]
    net_income = values["NET_INCOME_TTM"]
    if market_cap <= 0:
        return _invalid("Piyasa değeri sıfır veya negatif")
    if net_income <= 0:
        return _invalid("TTM net kâr sıfır veya negatif")
    return _FormulaOutcome(market_cap / net_income, "Hesaplandı")


def _price_to_book(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    market_cap = values["MARKET_CAP"]
    equity = values["OWNER_EQUITY"]
    if market_cap <= 0:
        return _invalid("Piyasa değeri sıfır veya negatif")
    if equity <= 0:
        return _invalid("Özkaynak sıfır veya negatif")
    return _FormulaOutcome(market_cap / equity, "Hesaplandı")


def _ev_to_ebitda(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    enterprise_value = values["ENTERPRISE_VALUE"]
    ebitda = values["EBITDA_TTM"]
    if enterprise_value <= 0:
        return _invalid("Firma değeri sıfır veya negatif")
    if ebitda <= 0:
        return _invalid("TTM FAVÖK sıfır veya negatif")
    return _FormulaOutcome(enterprise_value / ebitda, "Hesaplandı")


def _dividend_yield(values: Mapping[str, Decimal]) -> _FormulaOutcome:
    if values["MARKET_CAP"] <= 0:
        return _invalid("Piyasa değeri sıfır veya negatif")
    if values["NET_CASH_DIVIDEND"] < 0:
        return _invalid("Net nakit temettü negatif")
    return _FormulaOutcome(values["NET_CASH_DIVIDEND"] / values["MARKET_CAP"], "Hesaplandı")


_FORMULAS: Mapping[str, Formula] = {
    "RETURN_ON_EQUITY": _return_on_equity,
    "RETURN_ON_ASSETS": _return_on_assets,
    "NET_PROFIT_MARGIN": _net_profit_margin,
    "REVENUE_GROWTH_YOY": _revenue_growth,
    "NET_INCOME_GROWTH_YOY": _net_income_growth,
    "CURRENT_RATIO": _current_ratio,
    "DEBT_TO_EQUITY": _debt_to_equity,
    "NET_DEBT_TO_EBITDA": _net_debt_to_ebitda,
    "CFO_TO_NET_INCOME": _cfo_to_net_income,
    "PRICE_TO_EARNINGS": _price_to_earnings,
    "PRICE_TO_BOOK": _price_to_book,
    "EV_TO_EBITDA": _ev_to_ebitda,
    "DIVIDEND_YIELD": _dividend_yield,
}

_ISSUE_PRIORITY = {
    RatioStatus.UNVERIFIED_INPUT: 60,
    RatioStatus.CURRENCY_MISMATCH: 50,
    RatioStatus.SCOPE_MISMATCH: 40,
    RatioStatus.STALE_DATA: 30,
    RatioStatus.MISSING_INPUT: 20,
    RatioStatus.INVALID_DENOMINATOR: 10,
}


class RawRatioEngine:
    """Çekirdek rasyoları eval kullanmadan, sektör ve veri izleriyle hesaplar."""

    def __init__(self, sector_catalog: SectorCatalog | None = None) -> None:
        self.sector_catalog = sector_catalog or load_sector_catalog()
        catalog_codes = set(self.sector_catalog.ratio_catalog.ratios)
        formula_codes = set(_FORMULAS)
        if catalog_codes != formula_codes:
            missing = sorted(catalog_codes - formula_codes)
            unknown = sorted(formula_codes - catalog_codes)
            raise ValueError(
                "Rasyo formülleri katalogla eşleşmiyor; "
                f"eksik={missing}, bilinmeyen={unknown}"
            )

    def calculate(self, snapshot: MetricSnapshot, ratio_code: str) -> RatioResult:
        result = self._calculate(snapshot, ratio_code)
        definition = self.sector_catalog.ratio_catalog.ratios[result.ratio_code]
        return replace(result, period_basis=definition.period_basis,
                       catalog_version=self.sector_catalog.ratio_catalog.version)

    def _calculate(self, snapshot: MetricSnapshot, ratio_code: str) -> RatioResult:
        code = ratio_code.strip().upper()
        try:
            definition = self.sector_catalog.ratio_catalog.ratios[code]
        except KeyError as error:
            raise KeyError(f"Bilinmeyen rasyo kodu: {code}") from error

        classification = self.sector_catalog.classification_for(
            snapshot.company_code,
            snapshot.as_of,
        )
        profile = self.sector_catalog.profile_for_sector(classification.sector_group)
        if (
            snapshot.sector_group != classification.sector_group
            or snapshot.profile_code != profile.code
        ):
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=RatioStatus.SCOPE_MISMATCH,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason="MetricSnapshot sektör veya profil bilgisi point-in-time katalogla uyuşmuyor",
                flags=snapshot.flags,
                **_snapshot_metadata(snapshot),
            )

        if (
            profile.statement_scope_policy
            in {
                "consolidated_required",
                "consolidated_profitability_parent_solo_valuation",
            }
            and snapshot.is_consolidated is False
        ):
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=RatioStatus.SCOPE_MISMATCH,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason=(
                    f"{profile.name_tr} profili bu çekirdek rasyo için "
                    "konsolide finansal tablo gerektiriyor"
                ),
                flags=snapshot.flags,
                **_snapshot_metadata(snapshot),
            )

        applicability = self.sector_catalog.ratio_applicability(
            snapshot.company_code,
            code,
            snapshot.as_of,
        )
        if not applicability.applicable:
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=RatioStatus.NOT_APPLICABLE,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason=applicability.reason,
                flags=snapshot.flags,
                **_snapshot_metadata(snapshot),
            )

        metric_values: dict[str, MetricValue] = {}
        missing_codes: list[str] = []
        for input_code in definition.inputs:
            metric = snapshot.metric(input_code)
            if metric is None:
                missing_codes.append(input_code)
            else:
                metric_values[input_code] = metric

        if missing_codes:
            input_issues = [
                snapshot.issue(input_code)
                for input_code in missing_codes
                if snapshot.issue(input_code) is not None
            ]
            selected_issue = max(
                input_issues,
                key=lambda issue: _ISSUE_PRIORITY.get(issue.status, 0),
                default=None,
            )
            status = (
                selected_issue.status
                if selected_issue is not None
                else RatioStatus.MISSING_INPUT
            )
            details = "; ".join(
                f"{input_code}: "
                + (
                    snapshot.issue(input_code).reason
                    if snapshot.issue(input_code) is not None
                    else "değer yok"
                )
                for input_code in missing_codes
            )
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=status,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason=details,
                inputs={
                    input_code: metric.value
                    for input_code, metric in metric_values.items()
                },
                input_bases={
                    input_code: metric.basis
                    for input_code, metric in metric_values.items()
                },
                input_currencies={
                    input_code: metric.currency
                    for input_code, metric in metric_values.items()
                },
                source_report_ids=tuple(dict.fromkeys(_source_ids(metric_values)
                    + tuple(source for issue in input_issues for source in issue.source_ids))),
                flags=tuple(dict.fromkeys(_result_flags(
                    snapshot,
                    profile_status=profile.status,
                    sector_caution=applicability.caution,
                    metrics=metric_values,
                ) + tuple(flag for issue in input_issues for flag in issue.flags))),
                **_snapshot_metadata(snapshot),
            )

        currencies = {
            metric.currency
            for metric in metric_values.values()
            if metric.currency is not None
        }
        if len(currencies) > 1:
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=RatioStatus.CURRENCY_MISMATCH,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason="Rasyo girdileri farklı para birimlerinde: "
                + ", ".join(sorted(currencies)),
                inputs={
                    input_code: metric.value
                    for input_code, metric in metric_values.items()
                },
                input_bases={
                    input_code: metric.basis
                    for input_code, metric in metric_values.items()
                },
                input_currencies={
                    input_code: metric.currency
                    for input_code, metric in metric_values.items()
                },
                source_report_ids=_source_ids(metric_values),
                flags=_result_flags(
                    snapshot,
                    profile_status=profile.status,
                    sector_caution=applicability.caution,
                    metrics=metric_values,
                ),
                **_snapshot_metadata(snapshot),
            )

        raw_inputs = {
            input_code: metric.value
            for input_code, metric in metric_values.items()
        }
        outcome = _FORMULAS[code](raw_inputs)
        flags = tuple(
            dict.fromkeys(
                _result_flags(
                    snapshot,
                    profile_status=profile.status,
                    sector_caution=applicability.caution,
                    metrics=metric_values,
                )
                + outcome.flags
            )
        )
        input_bases = {
            input_code: metric.basis
            for input_code, metric in metric_values.items()
        }
        input_currencies = {
            input_code: metric.currency
            for input_code, metric in metric_values.items()
        }
        if outcome.value is None:
            return RatioResult(
                company_code=snapshot.company_code,
                ratio_code=code,
                as_of=snapshot.as_of,
                status=RatioStatus.INVALID_DENOMINATOR,
                value=None,
                unit=definition.unit,
                sector_group=classification.sector_group,
                profile_code=profile.code,
                reason=outcome.reason,
                inputs=raw_inputs,
                input_bases=input_bases,
                input_currencies=input_currencies,
                source_report_ids=_source_ids(metric_values),
                flags=flags,
                **_snapshot_metadata(snapshot),
            )

        return RatioResult(
            company_code=snapshot.company_code,
            ratio_code=code,
            as_of=snapshot.as_of,
            status=RatioStatus.OK,
            value=outcome.value,
            unit=definition.unit,
            sector_group=classification.sector_group,
            profile_code=profile.code,
            reason=outcome.reason,
            inputs=raw_inputs,
            input_bases=input_bases,
            input_currencies=input_currencies,
            source_report_ids=_source_ids(metric_values),
            flags=flags,
            **_snapshot_metadata(snapshot),
        )

    def calculate_all(self, snapshot: MetricSnapshot) -> tuple[RatioResult, ...]:
        return tuple(
            self.calculate(snapshot, ratio_code)
            for ratio_code in self.sector_catalog.ratio_catalog.ratios
        )

    def calculate_all_records(
        self,
        snapshot: MetricSnapshot,
    ) -> tuple[dict[str, object], ...]:
        """Ham Decimal değerlerini yuvarlamadan pandas uyumlu kayıtlar döndür."""
        return tuple(result.to_record() for result in self.calculate_all(snapshot))


def _source_ids(metrics: Mapping[str, MetricValue]) -> tuple[str, ...]:
    return tuple(
        dict.fromkeys(
            source_id
            for metric in metrics.values()
            for source_id in metric.source_ids
        )
    )


def _snapshot_metadata(snapshot: MetricSnapshot) -> dict[str, object]:
    return {
        "report_period_end": snapshot.report_period_end,
        "report_available_at": snapshot.report_available_at,
        "is_consolidated": snapshot.is_consolidated,
    }


def _result_flags(
    snapshot: MetricSnapshot,
    *,
    profile_status: str,
    sector_caution: bool,
    metrics: Mapping[str, MetricValue],
) -> tuple[str, ...]:
    flags = list(snapshot.flags)
    if sector_caution:
        flags.append("SECTOR_CAUTION")
    if "extension_required" in profile_status:
        flags.append("SECTOR_EXTENSION_PENDING")

    dependencies = list(metrics.values())
    if 'EBITDA_TTM' in metrics:
        dependencies.extend(snapshot.metrics[c] for c in ('OPERATING_PROFIT_TTM', 'D_AND_A_TTM')
                            if c in snapshot.metrics)
    flags.extend(flag for metric in dependencies for flag in metric.flags)
    bases = {metric.basis for metric in dependencies}
    if "same_filing_ytd_yoy" in bases:
        flags.append("SAME_FILING_YTD_YOY")
    if bases & {"ttm_ytd_plus_previous_fy_minus_previous_ytd",
                "ttm_ytd_plus_previous_fy_minus_same_filing_comparative"}:
        flags.append("CROSS_RELEASE_TTM")
    if "ttm_ytd_plus_previous_fy_minus_same_filing_comparative" in bases:
        flags.append("SAME_FILING_PRIOR_YTD")
    if "average_current_and_same_filing_lag_1y" in bases:
        flags.append("SAME_FILING_AVERAGE")
    if "ttm_same_filing_prior_fy_profit_from_equity" in bases:
        flags.extend(("SAME_FILING_TTM", "PRIOR_FY_PROFIT_FROM_EQUITY_STATEMENT"))
    if "average_current_and_lag_1y" in bases:
        flags.append("CROSS_RELEASE_AVERAGE")
    if "operating_profit_plus_depreciation" in bases:
        flags.append("APPROXIMATE_EBITDA")
    if "reported_comparable_lag_1y" in bases:
        flags.append("REPORTED_COMPARATIVE")
    return tuple(dict.fromkeys(flags))
