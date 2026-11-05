from datetime import date
import pytest
from src.providers.measurement_basis import policy_proves_restated_date


POLICY=('KARDEMİR VE BAĞLI ORTAKLIKLARI. 30 Haziran 2024 dönemine ait '
        'konsolide finansal tablolara ilişkin dipnotlar. Tüm tutarlar Türk Lirası olarak gösterilmiştir. '
        'TMS 29 standardı uygulanarak hazırlanmıştır. Şirket bu nedenle, 30 Haziran 2024 ve 2023 '
        'tarihli konsolide finansal tablolarını da, 30 Haziran 2024 tarihi itibarıyla '
        'satın alma gücü esasına göre sunmuştur.')


def test_explicit_own_period_policy_can_prove_the_purchasing_power_date():
    assert policy_proves_restated_date(POLICY,date(2024,6,30))


@pytest.mark.parametrize('text',[
    POLICY.replace('tablolarını da, 30 Haziran 2024','tablolarını da, 31 Aralık 2023'),
    POLICY.replace('sunmuştur','sunması gerekmektedir'),
    POLICY.replace('konsolide finansal tablolarını','bağlı ortaklığın finansal tablolarını'),
    POLICY.replace('Türk Lirası','ABD Doları'),
    POLICY.replace('TMS 29','TMS 34'),
])
def test_generic_wrong_date_subsidiary_or_foreign_currency_policy_is_not_approval(text):
    assert not policy_proves_restated_date(text,date(2024,6,30))


def test_a_correct_statement_for_another_reporting_date_cannot_be_reused():
    assert not policy_proves_restated_date(POLICY,date(2025,6,30))
