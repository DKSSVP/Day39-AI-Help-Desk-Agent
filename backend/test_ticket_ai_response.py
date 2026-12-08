import os
import pymysql
import requests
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

API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
BASE_URL = os.getenv(
    "OPENROUTER_BASE_URL",
    "https://openrouter.ai/api/v1"
).rstrip("/")
MODEL = os.getenv(
    "OPENROUTER_MODEL",
    "anthropic/claude-sonnet-4.6"
).strip()


def get_ticket(ticket_number):
    connection = None

    try:
        connection = pymysql.connect(**DB_CONFIG)

        query = f"""
            SELECT
                t.ticket_id,
                t.number,
                t.staff_id,
                t.team_id,
                t.status_id,
                c.subject,
                s.name AS status,
                te.body AS customer_message,
                te.poster,
                te.created AS message_created
            FROM `{PREFIX}ticket` AS t
            INNER JOIN `{PREFIX}ticket__cdata` AS c
                ON c.ticket_id = t.ticket_id
            INNER JOIN `{PREFIX}ticket_status` AS s
                ON s.id = t.status_id
            INNER JOIN `{PREFIX}thread` AS th
                ON th.object_id = t.ticket_id
                AND th.object_type = 'T'
            INNER JOIN `{PREFIX}thread_entry` AS te
                ON te.thread_id = th.id
            WHERE t.number = %s
              AND t.staff_id = 0
              AND t.team_id = 0
              AND te.type = 'M'
            ORDER BY te.created DESC
            LIMIT 1
        """

        with connection.cursor() as cursor:
            cursor.execute(query, (ticket_number,))
            return cursor.fetchone()

    finally:
        if connection:
            connection.close()


def generate_ai_response(ticket):
    endpoint = f"{BASE_URL}/chat/completions"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "X-Title": "Day 39 AI Help Desk Agent",
    }

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an experienced IT help desk support agent. "
                    "Generate professional, helpful and concise responses "
                    "to genuine customer support tickets. "
                    "Use only the information provided. "
                    "Never invent troubleshooting results or claim that "
                    "an issue has been resolved when it has not. "
                    "If the customer's message lacks information, "
                    "ask relevant clarifying questions. "
                    "Do not request passwords, OTPs or secret credentials. "
                    "Return only the customer-facing response."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Ticket Number: {ticket['number']}\n"
                    f"Subject: {ticket['subject']}\n"
                    f"Customer Message: {ticket['customer_message']}"
                ),
            },
        ],
        "temperature": 0.3,
        "max_tokens": 500,
    }

    response = requests.post(
        endpoint,
        headers=headers,
        json=payload,
        timeout=60,
    )

    if response.status_code != 200:
        raise RuntimeError(
            f"OpenRouter error HTTP {response.status_code}: "
            f"{response.text[:1000]}"
        )

    result = response.json()

    answer = (
        result.get("choices", [{}])[0]
        .get("message", {})
        .get("content")
    )

    if not isinstance(answer, str) or not answer.strip():
        raise RuntimeError("Claude returned an empty response.")

    return answer.strip(), result.get("usage", {})


def main():
    print("\n========== AI HELP DESK AGENT ==========\n")

    if not API_KEY:
        print("ERROR: OpenRouter API key is missing.")
        return

    ticket_number = "945313"

    print(f"Retrieving ticket: {ticket_number}")

    ticket = get_ticket(ticket_number)

    if not ticket:
        print("No matching unassigned ticket found.")
        return

    print("\nActual Ticket Details")
    print("-" * 50)
    print("Ticket:", ticket["number"])
    print("Subject:", ticket["subject"])
    print("Status:", ticket["status"])
    print("Customer Message:", ticket["customer_message"])

    if ticket["status"].lower() not in ("open", "reopened"):
        print("\nTicket is not eligible for processing.")
        return

    print("\nSending customer message to Claude...")

    answer, usage = generate_ai_response(ticket)

    print("\nAI-GENERATED CUSTOMER RESPONSE")
    print("-" * 50)
    print(answer)
    print("-" * 50)

    print("\nToken Usage:", usage)
    print("\nSUCCESS: AI response generated.")
    print("No reply was posted to osTicket.")


if __name__ == "__main__":
    main()