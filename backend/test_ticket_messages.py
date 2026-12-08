import os
import pymysql
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

PREFIX = os.getenv("OSTICKET_TABLE_PREFIX", "ost_")

if not PREFIX.replace("_", "").isalnum():
    raise ValueError("Invalid table prefix.")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3307")),
    "user": os.getenv("DB_USER", "osticket_user"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "osticket_db"),
    "connect_timeout": 10,
    "cursorclass": pymysql.cursors.DictCursor,
}


def inspect_ticket_messages():
    print("\n========== TICKET CONVERSATION INSPECTION ==========\n")

    if not DB_CONFIG["password"]:
        print("FAILED: Database password is missing.")
        return

    connection = None

    try:
        connection = pymysql.connect(**DB_CONFIG)

        query = f"""
            SELECT
                t.ticket_id,
                t.number AS ticket_number,
                t.user_email_id,
                u.default_email_id,
                ue.address AS ticket_email,
                due.address AS default_email,
                th.id AS thread_id,
                te.id AS entry_id,
                te.type AS entry_type,
                te.poster,
                te.title,
                te.body,
                te.created
            FROM `{PREFIX}ticket` AS t
            LEFT JOIN `{PREFIX}user` AS u
                ON u.id = t.user_id
            LEFT JOIN `{PREFIX}user_email` AS ue
                ON ue.id = t.user_email_id
            LEFT JOIN `{PREFIX}user_email` AS due
                ON due.id = u.default_email_id
            LEFT JOIN `{PREFIX}thread` AS th
                ON th.object_id = t.ticket_id
                AND th.object_type = 'T'
            LEFT JOIN `{PREFIX}thread_entry` AS te
                ON te.thread_id = th.id
            WHERE t.number IN ('945313', '292869')
            ORDER BY t.number, te.created
        """

        with connection.cursor() as cursor:
            cursor.execute(query)
            records = cursor.fetchall()

        if not records:
            print("No matching tickets found.")
            return

        current_ticket = None

        for record in records:
            ticket_number = record["ticket_number"]

            if ticket_number != current_ticket:
                current_ticket = ticket_number

                print("\n" + "=" * 55)
                print(f"TICKET: {ticket_number}")
                print(f"Internal ID: {record['ticket_id']}")
                print(f"Ticket Email: {record['ticket_email']}")
                print(f"Default Email: {record['default_email']}")
                print("=" * 55)

            if record["entry_id"] is None:
                print("No conversation entries found.")
                continue

            print(f"\nEntry ID: {record['entry_id']}")
            print(f"Entry Type: {record['entry_type']}")
            print(f"Poster: {record['poster']}")
            print(f"Title: {record['title']}")
            print(f"Created: {record['created']}")
            print("Message:")
            print(record["body"])
            print("-" * 55)

        print("\nCONVERSATION INSPECTION COMPLETED.")

    except pymysql.MySQLError as error:
        print("DATABASE QUERY FAILED:", str(error))

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    inspect_ticket_messages()