"""Evidence gates for daily prices, dividend installments and capital snapshots."""
from copy import deepcopy
from datetime import date
from decimal import Decimal as D
import json

import pytest

from src.services.forinvest_market import (
    _checked_source, compare_adjusted_bar, notice_coverage_complete, read_message,
    collect_capital_evidence, parse_share_profile, reviewed_capital_candidate,
    scope_interval_complete, make_scope_share_record, select_scope_share_record,
    reconcile_capital_anchor, review_current_capital, review_dividend_event,
)


def bar(value='50'):
    return dict(session_date=date(2026, 1, 2), **{k: D(value) for k in ('open', 'high', 'low', 'close')})


def test_daily_comparison_uses_only_actions_after_session_and_before_observation():
    events = [dict(Date=d, AdjustmentRatio=D(r)) for d, r in
              [('2026-01-02', '4'), ('2026-02-01', '2'), ('2026-12-01', '3')]]
    result = compare_adjusted_bar(bar(), bar('100'), events, date(2026, 11, 25))
    assert result['status'] == 'MATCH_AFTER_ADJUSTMENT'
    assert result['adjustment_factor'] == 2


def test_open_difference_cannot_be_hidden_by_matching_close():
    reference = bar()
    reference['open'] = D('49')
    assert compare_adjusted_bar(bar(), reference, [], date(2026, 1, 3))['status'] == 'UNEXPLAINED_DIFFERENCE'


@pytest.mark.parametrize('ratio', [None, D(0), D(-1)])
def test_missing_or_invalid_adjustment_is_blocked(ratio):
    event = dict(Date='2026-01-03', AdjustmentRatio=ratio)
    assert compare_adjusted_bar(bar(), bar(), [event], date(2026, 1, 4))['status'] == 'UNKNOWN_ADJUSTMENT_FACTOR'


def dividend():
    event = dict(Date='2026-04-13', Code='DOAS.E.BIST', GrossDividendAmount=D(15), NetDividendAmount=D('12.75'))
    notice = dict(code='DOAS', publishDate='2026-04-08T19:00:19+03:00', currency='TRY',
        kapUrl='https://www.kap.org.tr/Bildirim/1589325', parseStatus='parsed',
        paymentSchedule=[dict(payment='1. Taksit', finalExDate='2026-04-13', paymentDate='2026-04-15', recordDate='2026-04-14')],
        cashDividends=[dict(tradingCode='DOAS', payment='1. Taksit', grossAmount=D(15), netAmount=D('12.75'), withholdingRatePercent=D(15)),
                       dict(tradingCode='DOAS', payment='TOPLAM', grossAmount=D(30), netAmount=D('25.5'), withholdingRatePercent=D(15))])
    return event, notice


def test_dividend_uses_installment_not_total_and_preserves_payment_date():
    result = review_dividend_event(*dividend())
    assert result['status'] == 'MATCH_KAP_NOTICE_VIA_FORINVEST'
    assert result['payment_date'] == '2026-04-15'
    assert result['ex_date'] == '2026-04-13'
    assert result['net_amount'] == D('12.75')


@pytest.mark.parametrize('change,expected', [
    ('wrong_group', 'LISTED_GROUP_OR_PAYMENT_UNVERIFIED'),
    ('missing_payment', 'LISTED_GROUP_OR_PAYMENT_UNVERIFIED'),
    ('only_proposed_date', 'SCHEDULE_UNVERIFIED'),
    ('published_after_ex', 'NOTICE_IDENTITY_OR_AVAILABILITY_UNVERIFIED'),
    ('net_mismatch', 'AMOUNT_MISMATCH'),
    ('tax_mismatch', 'TAX_ARITHMETIC_MISMATCH'),
])
def test_bad_dividend_evidence_is_not_promoted(change, expected):
    event, notice = deepcopy(dividend())
    if change == 'wrong_group':
        notice['cashDividends'][0]['tradingCode'] = 'OTHER'
    elif change == 'missing_payment':
        del notice['paymentSchedule'][0]['paymentDate']
    elif change == 'only_proposed_date':
        notice['paymentSchedule'][0]['proposedExDate'] = notice['paymentSchedule'][0].pop('finalExDate')
    elif change == 'published_after_ex':
        notice['publishDate'] = '2026-04-14T10:00:00+03:00'
    elif change == 'net_mismatch':
        notice['cashDividends'][0]['netAmount'] = D('12')
    elif change == 'tax_mismatch':
        notice['cashDividends'][0]['withholdingRatePercent'] = D(10)
    assert review_dividend_event(event, notice)['status'] == expected


def test_nonstandard_published_tax_rate_is_preserved():
    event, notice = dividend()
    event.update(GrossDividendAmount=D('2.6'), NetDividendAmount=D('2.2506537'))
    notice['cashDividends'][0].update(grossAmount=D('2.6'), netAmount=D('2.2506537'), withholdingRatePercent=D('13.436396'))
    assert review_dividend_event(event, notice)['status'] == 'MATCH_KAP_NOTICE_VIA_FORINVEST'


def test_absence_of_notice_does_not_become_zero_dividend():
    event, _ = dividend()
    result = review_dividend_event(event, None)
    assert result['status'] == 'MISSING_NOTICE'
    assert result['net_amount'] == D('12.75')


def test_current_market_value_division_is_not_a_missing_capital_replacement():
    assert review_current_capital(dict(MarketValue=D(100), Close=D(10))) == 'MISSING_CAPITAL'
    assert review_current_capital(dict(Capital=D(10), MarketValue=D(100), Close=D(10))) == 'CURRENT_SNAPSHOT_CONSISTENT'
    assert review_current_capital(dict(Capital=D(20), MarketValue=D(100), Close=D(10))) == 'CURRENT_SNAPSHOT_MISMATCH'


def test_raw_json_decimal_takes_precedence_over_transport_number(tmp_path):
    path = tmp_path / 'message.json'
    path.write_text(json.dumps(dict(received_at='2026-11-25T10:00:00+00:00', response=dict(
        content=[dict(type='text', text='[{"Capital": 7184778041.963}]')],
        structuredContent=[dict(Capital=1)]))), encoding='utf-8')
    _, rows = read_message(path)
    assert rows[0]['Capital'] == D('7184778041.963')


def test_source_hash_and_path_guard(tmp_path):
    path = tmp_path / 'source.json'
    path.write_text('{}', encoding='utf-8')
    with pytest.raises(ValueError, match='identity'):
        _checked_source(tmp_path, 'source.json', 'incorrect')


def test_post_backtest_merger_is_reversed_instead_of_backdating_current_capital():
    result = reconcile_capital_anchor(D(988), date(2026, 11, 25), date(2026, 6, 30), D(494), 1,
        [dict(Date='2026-11-17', MergerAcquisitionIssuePercent=D(100))])
    assert result['status'] == 'CAPITAL_RECONCILES_AT_REPORTING_PRECISION'
    assert result['candidate_capital'] == 494
    assert 'shares_verified' not in result


def test_negative_event_unit_ambiguity_blocks_capital_reconstruction():
    result = reconcile_capital_anchor(D(417), date(2026, 11, 25), date(2026, 3, 31), D(435), 1,
        [dict(Date='2026-04-29', BonusIssuePercent=D('-0.0413793'))])
    assert result['status'] == 'AMBIGUOUS_NEGATIVE_EVENT_UNITS'
    assert result['candidate_capital'] == ''


def test_restricted_issue_is_included_in_capital_reconciliation():
    result = reconcile_capital_anchor(D(110), date(2026, 11, 25), date(2026, 6, 30), D(100), 1,
        [dict(Date='2026-10-15', RestrictedToExistingShareIssuePercent=D(10))])
    assert result['candidate_capital'] == 100


def test_rounded_provider_ratio_yields_warning_instead_of_exact_share_proof():
    result = reconcile_capital_anchor(D('9132064896.755'), date(2026, 11, 25), date(2026, 6, 30),
        D(8430000000), 1, [dict(Date='2026-10-15', RestrictedToExistingShareIssuePercent=D('8.32817'))])
    assert result['status'] == 'PROVIDER_RATIO_ROUNDING_WARNING_NOT_EXACT_SHARES'
    assert result['candidate_lower_bound'] <= D(8430000000) <= result['candidate_upper_bound']


def test_reporting_rounding_does_not_hide_material_capital_mismatch():
    okay = reconcile_capital_anchor(D('141771582.28'), date(2026, 11, 25), date(2026, 6, 30), D(141772000), 1000, [])
    bad = reconcile_capital_anchor(D(141770000), date(2026, 11, 25), date(2026, 6, 30), D(141772000), 1000, [])
    assert okay['status'] == 'CAPITAL_RECONCILES_AT_REPORTING_PRECISION'
    assert bad['status'] == 'CAPITAL_REQUIRES_SOURCE_REVIEW'


@pytest.mark.parametrize('continuation_start,unavailable,expected', [
    ('2026-05-20', 0, True), ('2026-05-19', 0, False), ('2026-05-20', 1, False),
])
def test_dividend_index_needs_overlap_and_no_unavailable_content(continuation_start, unavailable, expected):
    first = dict(to='2026-10-23', complete=False, scannedBackTo='2026-05-20T16:00:00+03:00', contentUnavailableCount=0)
    second = dict(to=continuation_start, complete=True, **{'from':'2024-10-01'}, contentUnavailableCount=unavailable)
    assert notice_coverage_complete([second, first], date(2024, 10, 23), date(2026, 10, 23)) is expected


def profile_fixture(rows, capital='100'):
    return (('<div><div><span>Ödenmiş/Çıkarılmış Sermaye</span></div><span>' + capital + '</span></div>'
        '<table><tr><th>Pay Grubu</th><th>Nama / Hamiline</th><th>Beher Payın Nominal Değeri (TL)</th>'
        '<th>Para Birimi</th><th>Payların Nominal Değeri</th><th>Para Birimi</th><th>Sermayeye Oranı</th>'
        '<th>İmtiyaz Türü</th><th>Borsada İşlem Görüp Görmediği(*)</th></tr>') +
        ''.join('<tr>' + ''.join('<td>' + c + '</td>' for c in row) + '</tr>' for row in rows) + '</table>').encode('utf-8')


def test_profile_keeps_unlisted_group_and_legal_nominal_separate():
    result = parse_share_profile(profile_fixture([
        ['A', 'Nama', '0,01', 'TRY', '20', 'TRY', '20', 'Oy hakkı', 'İşlem Görmüyor'],
        ['B', 'Nama', '0,01', 'TRY', '80', 'TRY', '80', '-', 'İşlem Görüyor']]))
    assert result['current_profile_complete']
    assert result['capital'] == 100
    assert result['traded_group_count'] == 1
    assert len(result['groups']) == 2
    assert result['groups'][0]['traded'] is False
    assert result['groups'][0]['legal_nominal'] == D('0.01')
    assert result['historical_scope_certified'] is False


@pytest.mark.parametrize('row', [
    ['A', 'Nama', '0,01', 'TRY', '80'],
    ['A', 'Nama', '', '', '100', '', '', '', ''],
    ['A', 'Nama', '0,01', 'TRY', '80', 'TRY', '80', '-', 'İşlem Görüyor'],
])
def test_incomplete_or_unreconciled_profile_never_fills_missing_fields(row):
    result = parse_share_profile(profile_fixture([row]))
    assert result['current_profile_complete'] is False
    assert result['historical_scope_certified'] is False


def test_duplicate_profile_group_is_not_a_complete_class_set():
    row = ['A', 'Nama', '1', 'TRY', '50', 'TRY', '50', '-', 'İşlem Görüyor']
    assert parse_share_profile(profile_fixture([row, row]))['current_profile_complete'] is False


def test_profile_retains_more_precise_group_capital_with_display_warning():
    row = ['-', 'Nama', '0,01', 'TRY', '9.132.064.896,755', 'TRY', '100', '-', 'İşlem Görüyor']
    result = parse_share_profile(profile_fixture([row], capital='9.132.064.896,76'))
    assert result['current_profile_complete']
    assert result['capital'] == D('9132064896.755')
    assert result['scalar_capital'] == D('9132064896.76')
    assert result['scalar_display_precision_warning'] is True


def exact_event(market='2026-04-29', registered='2026-04-27'):
    return dict(market_date=market, registration_date=registered,
                prior_capital='435', target_capital='417')


def test_registration_date_never_substitutes_for_market_quantity_date():
    actions = [dict(Date='2026-04-29', BonusIssuePercent=D('-0.0413793'))]
    values = [reviewed_capital_candidate(D(417), date(2026, 11, 25), date(2026, 4, 28), actions,
        [exact_event()], basis=basis) for basis in ('registered', 'market')]
    assert values == [D(417), D(435)]


def test_old_registered_balance_can_match_after_rights_price_adjustment():
    actions = [dict(Date='2025-12-09', RightsIssuePercent=100)]
    review = dict(market_date='2025-12-09', registration_date='2026-02-10',
                  prior_capital='650', target_capital='1300')
    assert reviewed_capital_candidate(D(1300), date(2026, 11, 25), date(2025, 12, 31),
        actions, [review], basis='registered') == 650
    assert reviewed_capital_candidate(D(1300), date(2026, 11, 25), date(2025, 12, 31),
        actions, [review], basis='market') == 1300


def test_exact_amount_overrides_fractional_negative_provider_field_only_with_review():
    actions = [dict(Date='2026-04-29', BonusIssuePercent=D('-0.0413793'))]
    assert reviewed_capital_candidate(D(417), date(2026, 11, 25), date(2026, 3, 31), actions,
        [exact_event()], basis='market') == 435
    with pytest.raises(ValueError, match='Ambiguous'):
        reviewed_capital_candidate(D(417), date(2026, 11, 25), date(2026, 3, 31), actions, [], basis='market')


def test_unknown_registration_date_does_not_become_a_dated_balance():
    actions = [dict(Date='2026-04-29', BonusIssuePercent=100)]
    with pytest.raises(ValueError, match='unknown'):
        reviewed_capital_candidate(D(417), date(2026, 11, 25), date(2026, 5, 1), actions,
            [exact_event(registered=None)], basis='registered')


def test_review_cannot_invent_a_provider_event():
    with pytest.raises(ValueError, match='missing'):
        reviewed_capital_candidate(D(417), date(2026, 11, 25), date(2026, 3, 31), [],
            [exact_event()], basis='market')


def test_collector_reuses_exact_bytes_without_duplicate_zip_members(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import zipfile
    calls = []
    def get(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(content=b'<html>original</html>', status_code=200, raise_for_status=lambda: None)
    monkeypatch.setattr('requests.get', get)
    monkeypatch.setattr('src.services.forinvest_market.time.sleep', lambda _: None)
    sources = {'notices/123.html': 'https://www.kap.org.tr/tr/Bildirim/123'}
    path = collect_capital_evidence(tmp_path, sources)
    before = path.read_bytes()
    collect_capital_evidence(tmp_path, sources)
    assert len(calls) == 1
    assert path.read_bytes() == before
    with zipfile.ZipFile(path) as archive:
        assert len(archive.namelist()) == 2


def test_collector_stops_at_rate_limit_and_blocks_followup_requests(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import zipfile
    calls = []
    def get(*args, **kwargs):
        calls.append(args)
        return SimpleNamespace(content=b'rate limit', status_code=429, raise_for_status=lambda: None)
    monkeypatch.setattr('requests.get', get)
    with pytest.raises(ValueError, match='limit'):
        collect_capital_evidence(tmp_path, {'notices/123.html':'https://www.kap.org.tr/tr/Bildirim/123',
                                          'notices/124.html':'https://www.kap.org.tr/tr/Bildirim/124'})
    with zipfile.ZipFile(tmp_path/'capital_evidence.zip') as archive:
        assert archive.read('notices/123.html') == b'rate limit'
    with pytest.raises(ValueError, match='limit'):
        collect_capital_evidence(tmp_path, {'notices/125.html':'https://www.kap.org.tr/tr/Bildirim/125'})
    assert len(calls) == 1


@pytest.mark.parametrize('name,url', [
    ('../notices/123.html','https://www.kap.org.tr/tr/Bildirim/123'),
    ('notices/123.html','https://example.com/123'),
])
def test_collector_rejects_unapproved_hosts_and_paths(tmp_path, name, url):
    with pytest.raises(ValueError, match='official'):
        collect_capital_evidence(tmp_path, {name:url})


def test_streamed_kap_row_is_reconstructed_without_evaluating_javascript():
    content = profile_fixture([
        ['A','Nama','0,01','TRY','20','TRY','20','Oy','İşlem Görmüyor']]).decode()
    content = content.replace('</table>', '<template id="P:1"></template></table>')
    content += ('<table hidden><tbody id="S:1"><tr>' + ''.join('<td>'+v+'</td>' for v in
        ['B','Nama','0,01','TRY','80','TRY','80','-','İşlem Görüyor']) + '</tr></tbody></table>'
        '<script>$RS("S:1","P:1")</script><script>throw new Error("never execute")</script>')
    result = parse_share_profile(content.encode())
    assert result['current_profile_complete']
    assert result['fragment_moves'] == 1
    assert [g['group'] for g in result['groups']] == ['A','B']
    assert result['traded_group_count'] == 1


def test_unresolved_stream_fragment_does_not_supply_a_missing_class():
    content = profile_fixture([
        ['A','Nama','1','TRY','20','TRY','20','-','İşlem Görüyor']]).decode()
    content += '<script>$RS("S:1","P:1")</script>'
    result = parse_share_profile(content.encode())
    assert result['current_profile_complete'] is False
    assert result['unresolved_fragments'] == [('S:1','P:1')]


def test_stream_call_inside_javascript_string_is_not_source_evidence():
    content = profile_fixture([
        ['A','Nama','1','TRY','100','TRY','100','-','İşlem Görüyor']]).decode()
    content += '<script>const example = \'$RS("S:1","P:1")\';</script>'
    result = parse_share_profile(content.encode())
    assert result['fragment_moves'] == 0
    assert result['unresolved_fragments'] == []


@pytest.mark.parametrize('last,count,expected', [
    (date(2025, 12, 31), 1999, True), (date(2025, 12, 30), 10, False),
    (date(2025, 12, 31), 2000, False),
])
def test_scope_queries_must_cover_every_day_and_stay_below_cap(last, count, expected):
    intervals = [(date(2025,10,23),last,count),(date(2026,1,1),date(2026,10,23),100)]
    assert scope_interval_complete(intervals,date(2025,10,23),date(2026,10,23)) is expected


def scope_record_args():
    from datetime import datetime
    from src.providers.kap_capital import ISTANBUL
    return dict(company_code='TEST',capital=D(1000),legal_nominal=D('0.01'),quoted_nominal=D(1),
        effective_date=date(2026,4,29),published_at=[datetime(2026,4,29,17,31,tzinfo=ISTANBUL)],
        through=date(2026,10,23),fetched_at=datetime(2026,11,25,12,tzinfo=ISTANBUL),
        class_count=1,group_capital=D(1200),prior_capital=D(1200),scope_complete=True,
        source_id='fixture',source_url='https://www.kap.org.tr/tr/Bildirim/123',verification_source='synthetic-test')


def test_scoped_quantity_does_not_use_legal_nominal_as_the_price_multiplier():
    row = make_scope_share_record(**scope_record_args())
    assert row.validation_status == 'VERIFIED'
    assert row.shares_outstanding == 1000
    assert row.nominal_value == 1
    assert row.legal_share_nominal_value == D('0.01')
    assert row.shares_outstanding != row.paid_in_capital / row.legal_share_nominal_value


def test_scoped_quantity_waits_for_publication_and_expires_at_review_boundary():
    from datetime import datetime, timezone
    from src.providers.kap_capital import ISTANBUL
    row = make_scope_share_record(**scope_record_args())
    assert select_scope_share_record([row],company_code='TEST',as_of=datetime(2026,4,29,14,tzinfo=timezone.utc)) is None
    assert select_scope_share_record([row],company_code='TEST',as_of=datetime(2026,4,29,15,tzinfo=timezone.utc)) == row
    assert select_scope_share_record([row],company_code='TEST',as_of=datetime(2026,10,24,tzinfo=ISTANBUL)) is None


@pytest.mark.parametrize('change', ['scope', 'classes', 'sum', 'zero_unit', 'future_metadata'])
def test_missing_scope_or_current_only_metadata_cannot_become_a_historical_approval(change):
    from datetime import datetime
    from src.providers.kap_capital import ISTANBUL
    args = scope_record_args()
    if change == 'scope': args['scope_complete'] = False
    elif change == 'classes': args['class_count'] = 2
    elif change == 'sum': args['group_capital'] = D(1199)
    elif change == 'zero_unit': args['quoted_nominal'] = D(0)
    else: args['published_at'] = [datetime(2026,11,25,tzinfo=ISTANBUL)]
    with pytest.raises(ValueError): make_scope_share_record(**args)


def test_zip_message_reader_preserves_raw_decimal_precision():
    payload = json.dumps(dict(received_at='2026-11-25T10:00:00+00:00',response=dict(content=[dict(
        type='text',text='[{"Capital": 9132064896.755}]')]))).encode()
    _, rows = read_message(content=payload)
    assert rows[0]['Capital'] == D('9132064896.755')


def test_cached_query_is_bound_to_exact_post_body(tmp_path, monkeypatch):
    from types import SimpleNamespace
    calls = []
    def post(*args, **kwargs):
        calls.append(kwargs['json'])
        return SimpleNamespace(content=b'[]', status_code=200, raise_for_status=lambda: None)
    monkeypatch.setattr('requests.post',post)
    monkeypatch.setattr('src.services.forinvest_market.time.sleep',lambda _:None)
    source = {'queries/scope.json':dict(url='https://www.kap.org.tr/tr/api/disclosure/members/byCriteria',
        method='POST',json=dict(fromDate='2025-10-23',toDate='2026-10-23',subjectList=[]))}
    collect_capital_evidence(tmp_path,source)
    collect_capital_evidence(tmp_path,source)
    source['queries/scope.json']['json']['toDate'] = '2026-11-25'
    with pytest.raises(ValueError,match='identity'):
        collect_capital_evidence(tmp_path,source)
    assert len(calls) == 1
