"""Daily dividend accounting contract; not a portfolio execution/return engine."""
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
import tomllib

from src.providers.dividends import CashDividendEvent

DEFAULT_POLICY = Path(__file__).resolve().parents[2] / "config/portfolio_policy.toml"
CONTRACT = dict(
    required_price_basis="RAW_TRADED", quantity_basis="QUOTED_NOMINAL_UNITS",
    entitlement="POSITION_BEFORE_EX_DATE_OPEN", receivable_recognition="EX_DATE",
    cash_recognition="PAYMENT_DATE_END_OF_DAY",
    reinvestment="NEXT_REBALANCE_STRICTLY_AFTER_PAYMENT_DATE",
    missing_event_policy="BLOCK_AFFECTED_HOLDING_RETURN",
    tax_profile="KAP_REPORTED_TRADED_CLASS_NET_NO_FURTHER_TAX_CALCULATION",
)


@dataclass(frozen=True)
class PortfolioPolicy:
    version: str
    dividend_basis: str
    required_price_basis: str = "RAW_TRADED"

    def __post_init__(self):
        if self.dividend_basis not in {"NET", "GROSS"} or self.required_price_basis != "RAW_TRADED":
            raise ValueError("Unsupported dividend/price-basis combination")

    def gross_comparison(self):
        return replace(self, dividend_basis="GROSS")


def load_portfolio_policy(path=DEFAULT_POLICY):
    config = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    if config.get("schema_version") != 1 or any(config.get(k) != v for k,v in CONTRACT.items()):
        raise ValueError("Unsupported portfolio accounting contract")
    if config.get("comparison_dividend_basis") != "GROSS":
        raise ValueError("Gross comparison required")
    return PortfolioPolicy(config["version"], config["primary_dividend_basis"])


def dividend_cash_per_unit(event: CashDividendEvent, policy: PortfolioPolicy, *, price_basis):
    """Use reported amounts unchanged; reject adjusted or unproved execution bars."""
    if price_basis != policy.required_price_basis:
        raise ValueError("Explicit corporate actions require reviewed raw traded OHLC")
    if event.quoted_nominal_unit_try != Decimal(1):
        raise ValueError("Unsupported dividend quoted-unit basis")
    gross,net = event.gross_per_unit,event.net_per_unit
    if not gross.is_finite() or not net.is_finite() or not Decimal(0) <= net <= gross or gross <= 0:
        raise ValueError("Missing or invalid reported dividend terms")
    return net if policy.dividend_basis == "NET" else gross


def dividend_day_end_balances(event, *, quoted_units_before_ex, day: date, policy, price_basis):
    """Cumulative balances for ONE right, not cash movements to sum over days.

    Caller snapshots units held immediately before ex-date opening. Selling
    later cannot erase that snapshot. No legal-share conversion or tax imputation.
    Cash becomes spendable for rebalancing strictly AFTER the payment date.
    """
    if not isinstance(quoted_units_before_ex, Decimal) or not quoted_units_before_ex.is_finite() or quoted_units_before_ex < 0:
        raise ValueError("Finite nonnegative Decimal quoted units required")
    per_unit = dividend_cash_per_unit(event, policy, price_basis=price_basis)
    known = event.available_at.date() <= day
    entitled = day >= event.ex_date and known
    amount = quoted_units_before_ex * per_unit if entitled else Decimal(0)
    return dict(entitlement=amount,
                receivable=amount if day < event.payment_date else Decimal(0),
                paid_cash=amount if day >= event.payment_date else Decimal(0),
                cash_eligible_for_rebalance=amount if day > event.payment_date else Decimal(0))
