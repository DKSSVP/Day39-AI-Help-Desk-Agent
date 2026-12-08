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
    "cursorclass": pymysql.cursors.DictCursor,
}

TABLE_PREFIX = os.getenv("OSTICKET_TABLE_PREFIX", "ost_")

if not TABLE_PREFIX.replace("_", "").isalnum():
    raise ValueError("Invalid database table prefix.")

TICKET_TABLE = f"`{TABLE_PREFIX}ticket`"
STATUS_TABLE = f"`{TABLE_PREFIX}ticket_status`"
CDATA_TABLE = f"`{TABLE_PREFIX}ticket__cdata`"
USER_TABLE = f"`{TABLE_PREFIX}user`"
EMAIL_TABLE = f"`{TABLE_PREFIX}user_email`"


def test_unassigned_tickets():
    print("\n========== UNASSIGNED TICKET RETRIEVAL ==========\n")

    if not DB_CONFIG["password"]:
        print("FAILED: Database password is missing.")
        return

    connection = None

    try:
        connection = pymysql.connect(**DB_CONFIG)

        print("SUCCESS: Connected to osTicket database.")

        query = f"""
            SELECT
                t.ticket_id,
                t.number AS ticket_number,
                c.subject,
                s.name AS status,
                t.staff_id,
                t.team_id,
                u.name AS customer_name,
                e.address AS customer_email,
                t.created
            FROM {TICKET_TABLE} AS t
            LEFT JOIN {CDATA_TABLE} AS c
                ON c.ticket_id = t.ticket_id
            LEFT JOIN {STATUS_TABLE} AS s
                ON s.id = t.status_id
            LEFT JOIN {USER_TABLE} AS u
                ON u.id = t.user_id
            LEFT JOIN {EMAIL_TABLE} AS e
                ON e.id = t.user_email_id
            WHERE t.staff_id = 0
              AND t.team_id = 0
            ORDER BY t.created DESC
            LIMIT 20
        """

        with connection.cursor() as cursor:
            cursor.execute(query)
            tickets = cursor.fetchall()

        print(f"\nUnassigned ticket candidates found: {len(tickets)}")

        if not tickets:
            print("No matching unassigned tickets found.")
            return

        print("\n---------- TICKET DETAILS ----------\n")

        for ticket in tickets:
            print(f"Ticket Number : {ticket['ticket_number']}")
            print(f"Internal ID   : {ticket['ticket_id']}")
            print(f"Subject       : {ticket['subject']}")
            print(f"Status        : {ticket['status']}")
            print(f"Staff ID      : {ticket['staff_id']}")
            print(f"Team ID       : {ticket['team_id']}")
            print(f"Customer      : {ticket['customer_name']}")
            print(f"Email         : {ticket['customer_email']}")
            print(f"Created       : {ticket['created']}")
            print("-" * 50)

        print("\nTICKET RETRIEVAL TEST COMPLETED.")

    except pymysql.MySQLError as error:
        print("DATABASE QUERY FAILED.")
        print("Error:", str(error))

    finally:
        if connection:
            connection.close()


if __name__ == "__main__":
    test_unassigned_tickets()