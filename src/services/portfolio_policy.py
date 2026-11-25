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
        if (self.required_price_basis,self.dividend_basis) not in {
                ('RAW_TRADED','NET'),('RAW_TRADED','GROSS'),('CORPORATE_ACTION_ADJUSTED','EMBEDDED')}:
            raise ValueError("Unsupported dividend/price-basis combination")

    def gross_comparison(self):
        if self.dividend_basis=='EMBEDDED':
            raise ValueError('Provider-adjusted returns cannot be relabeled as separate net/gross cash portfolios')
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
    if policy.dividend_basis=='EMBEDDED':
        return Decimal(0)  # The price series already contains the adjustment.
    if event.quoted_nominal_unit_try != Decimal(1):
        raise ValueError("Unsupported dividend quoted-unit basis")
    gross,net = event.gross_per_unit,event.net_per_unit
    if not gross.is_finite() or not net.is_finite() or not Decimal(0) <= net <= gross or gross <= 0:
        raise ValueError("Missing or invalid reported dividend terms")
    return net if policy.dividend_basis == "NET" else gross


def adjusted_interval_return(start_close,end_close,*,policy,dividends=(),capital_actions=()):
    """Provider-adjusted price change, without cash dividends or share multipliers.

    This is an index-like return observation, not a simulated cash execution or
    an independently verified NET/GROSS total-return convention.
    """
    if (policy.required_price_basis,policy.dividend_basis)!=('CORPORATE_ACTION_ADJUSTED','EMBEDDED'):
        raise ValueError('An explicit embedded adjusted-price policy is required')
    if any(not isinstance(v,Decimal) or not v.is_finite() or v<=0 for v in (start_close,end_close)):
        raise ValueError('Positive finite Decimal adjusted closes required')
    return dict(price_basis=policy.required_price_basis,dividend_basis='EMBEDDED',
        provider_adjusted_return=end_close/start_close-Decimal(1),
        separate_dividend_cash=Decimal(0),separate_share_multiplier=Decimal(1),
        cash_events_not_added=len(tuple(dividends)),capital_events_not_applied=len(tuple(capital_actions)),
        raw_execution_allowed=False,net_return=None,gross_return=None)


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
