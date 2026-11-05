from datetime import date
import pytest
from scripts.build_financial_scores import monthly_cutoffs
from scripts import build_financial_scores
from unittest.mock import patch


def test_default_history_and_single_month_share_the_same_dated_cutoff():
    history=monthly_cutoffs()
    assert len(history)==13
    assert history[0].date()==date(2025,10,23)
    assert history[-1].date()==date(2026,10,23)
    assert monthly_cutoffs(date(2025,10,23))==(history[0],)
    assert all(cutoff.tzinfo is not None and cutoff.hour==23 and cutoff.minute==59
               and cutoff.second==59 for cutoff in history)


@pytest.mark.parametrize('cutoff',[date(2025,9,23),date(2026,11,23),date(2025,10,24)])
def test_arbitrary_dates_cannot_extend_the_historical_information_window(cutoff):
    with pytest.raises(ValueError):
        monthly_cutoffs(cutoff)


def test_single_month_requires_a_separate_output_before_reading_or_writing_data(monkeypatch):
    monkeypatch.setattr('sys.argv',['build_financial_scores','--as-of','2025-10-23'])
    with patch.object(build_financial_scores,'load_financial_reports') as loader:
        with pytest.raises(SystemExit) as error:
            build_financial_scores.main()
        assert error.value.code==2
        loader.assert_not_called()
