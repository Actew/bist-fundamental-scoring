from src.database import test_connection


def main() -> None:
    database_name, user_name = test_connection()

    print("PostgreSQL bağlantısı başarılı.")
    print(f"Veritabanı: {database_name}")
    print(f"Kullanıcı: {user_name}")


if __name__ == "__main__":
    main()