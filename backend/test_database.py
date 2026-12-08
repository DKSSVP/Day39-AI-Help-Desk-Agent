import os
import pymysql
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3307")),
    "user": os.getenv("DB_USER", "osticket_user"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "osticket_db"),
    "connect_timeout": 10,
}

TABLE_PREFIX = os.getenv("OSTICKET_TABLE_PREFIX", "ost_")

EXPECTED_TABLES = [
    "ticket",
    "ticket_status",
    "ticket__cdata",
    "thread",
    "thread_entry",
    "user",
    "user_email",
    "staff",
    "team",
    "department",
]


def test_database():
    print("\n========== OSTICKET DATABASE TEST ==========\n")

    if not DB_CONFIG["password"]:
        print("FAILED: Database password is missing.")
        return

    if not TABLE_PREFIX.replace("_", "").isalnum():
        print("FAILED: Invalid table prefix.")
        return

    connection = None

    try:
        connection = pymysql.connect(**DB_CONFIG)

        print("SUCCESS: Database connection established.")
        print(f"Database: {DB_CONFIG['database']}")
        print("\nInspecting osTicket tables...\n")

        with connection.cursor() as cursor:
            cursor.execute("SHOW TABLES")
            existing_tables = {
                row[0] for row in cursor.fetchall()
            }

            for table_name in EXPECTED_TABLES:
                full_table_name = f"{TABLE_PREFIX}{table_name}"

                print(f"\n--- {full_table_name} ---")

                if full_table_name not in existing_tables:
                    print("Table not found.")
                    continue

                cursor.execute(
                    f"SHOW COLUMNS FROM `{full_table_name}`"
                )

                columns = cursor.fetchall()

                for column in columns:
                    print(
                        f"{column[0]} | "
                        f"{column[1]} | "
                        f"Nullable: {column[2]} | "
                        f"Key: {column[3]}"
                    )

        print("\nDATABASE SCHEMA INSPECTION COMPLETED.")

    except pymysql.MySQLError as error:
        print("DATABASE TEST FAILED.")
        print("Error:", str(error))

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_database()