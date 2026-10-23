from sqlalchemy.dialects.postgresql import insert

from src.database import SessionLocal
from src.models import Company

COMPANIES = [
    {
        "ticker": "AKCNS",
        "company_name": "AKÇANSA ÇİMENTO SANAYİ VE TİCARET A.Ş.",
        "sector": "İMALAT / TAŞ VE TOPRAĞA DAYALI",
        "kap_member_id": "838",
    },
    {
        "ticker": "CIMSA",
        "company_name": "ÇİMSA ÇİMENTO SANAYİ VE TİCARET A.Ş.",
        "sector": "İMALAT / TAŞ VE TOPRAĞA DAYALI",
        "kap_member_id": "908",
    },
    {
        "ticker": "OYAKC",
        "company_name": "OYAK ÇİMENTO FABRİKALARI A.Ş.",
        "sector": "İMALAT / TAŞ VE TOPRAĞA DAYALI",
        "kap_member_id": "1019",
    },
    {
        "ticker": "BUCIM",
        "company_name": "BURSA ÇİMENTO FABRİKASI A.Ş.",
        "sector": "İMALAT / TAŞ VE TOPRAĞA DAYALI",
        "kap_member_id": "895",
    },
    {
        "ticker": "BTCIM",
        "company_name": "BATIÇİM BATI ANADOLU SANAYİ VE TİCARET A.Ş.",
        "sector": "İMALAT / TAŞ VE TOPRAĞA DAYALI",
        "kap_member_id": "877",
    },
]


def seed_companies() -> None:
    statement = insert(Company).values(COMPANIES)

    statement = statement.on_conflict_do_update(
        index_elements=[Company.ticker],
        set_={"company_name": statement.excluded.company_name,
            "sector": statement.excluded.sector,
            "kap_member_id": statement.excluded.kap_member_id,},

    )

    with SessionLocal.begin() as session:
        session.execute(statement)


if __name__ == "__main__":
    seed_companies()
    print("Şirket kayıtları başarıyla eklendi veya güncellendi.")