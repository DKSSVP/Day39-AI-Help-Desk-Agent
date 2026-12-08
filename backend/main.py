import logging
import os
import re
from pathlib import Path

import pymysql
import requests
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
LOG_DIR = BASE_DIR / "logs"

LOG_DIR.mkdir(exist_ok=True)
load_dotenv(BASE_DIR / ".env")

PREFIX = os.getenv("OSTICKET_TABLE_PREFIX", "ost_").strip()

if not re.fullmatch(r"[A-Za-z0-9_]+", PREFIX):
    raise RuntimeError("Invalid osTicket table prefix.")

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "3307")),
    "user": os.getenv("DB_USER", "osticket_user"),
    "password": os.getenv("DB_PASSWORD", ""),
    "database": os.getenv("DB_NAME", "osticket_db"),
    "connect_timeout": 8,
    "read_timeout": 15,
    "cursorclass": pymysql.cursors.DictCursor,
    "charset": "utf8mb4",
}

GROQ_KEY = os.getenv("GROQ_API_KEY", "").strip()

GROQ_BASE = os.getenv(
    "GROQ_BASE_URL",
    "https://api.groq.com/openai/v1"
).strip().rstrip("/")

GROQ_MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
).strip()

OSTICKET_BASE = os.getenv(
    "OSTICKET_BASE_URL",
    "http://127.0.0.1/osticket"
).strip().rstrip("/")

logging.basicConfig(
    filename=LOG_DIR / "day39.log",
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger("day39")

app = FastAPI(title="Day 39 - AI Help Desk Agent")


def get_connection():
    if not DB_CONFIG["password"]:
        raise HTTPException(
            status_code=500,
            detail="Database password is missing from .env."
        )

    try:
        return pymysql.connect(**DB_CONFIG)

    except pymysql.MySQLError:
        logger.exception("Database connection failed")
        raise HTTPException(
            status_code=503,
            detail="Database connection failed. Check XAMPP MariaDB."
        )


def get_unassigned_query():
    return f"""
        SELECT
            t.ticket_id,
            t.number,
            c.subject,
            s.name AS status,
            s.state AS status_state,
            u.name AS customer_name,
            ue.address AS customer_email,
            te.body AS latest_customer_message,
            te.created AS message_created,
            t.created
        FROM `{PREFIX}ticket` AS t

        INNER JOIN `{PREFIX}ticket__cdata` AS c
            ON c.ticket_id = t.ticket_id

        INNER JOIN `{PREFIX}ticket_status` AS s
            ON s.id = t.status_id

        LEFT JOIN `{PREFIX}user` AS u
            ON u.id = t.user_id

        LEFT JOIN `{PREFIX}user_email` AS ue
            ON ue.id = u.default_email_id

        LEFT JOIN `{PREFIX}thread` AS th
            ON th.object_id = t.ticket_id
            AND th.object_type = 'T'

        LEFT JOIN `{PREFIX}thread_entry` AS te
            ON te.thread_id = th.id
            AND te.id = (
                SELECT MAX(te2.id)
                FROM `{PREFIX}thread_entry` AS te2
                WHERE te2.thread_id = th.id
                  AND te2.type = 'M'
                  AND te2.user_id > 0
            )

        WHERE t.staff_id = 0
          AND t.team_id = 0
          AND LOWER(s.state) = 'open'

        ORDER BY t.created DESC
        LIMIT 100
    """


def get_ticket(ticket_id):
    query = f"""
        SELECT
            t.ticket_id,
            t.number,
            t.staff_id,
            t.team_id,
            t.status_id,
            c.subject,
            s.name AS status,
            s.state AS status_state,
            u.name AS customer_name,
            ue.address AS customer_email,
            te.body AS customer_message

        FROM `{PREFIX}ticket` AS t

        INNER JOIN `{PREFIX}ticket__cdata` AS c
            ON c.ticket_id = t.ticket_id

        INNER JOIN `{PREFIX}ticket_status` AS s
            ON s.id = t.status_id

        LEFT JOIN `{PREFIX}user` AS u
            ON u.id = t.user_id

        LEFT JOIN `{PREFIX}user_email` AS ue
            ON ue.id = u.default_email_id

        LEFT JOIN `{PREFIX}thread` AS th
            ON th.object_id = t.ticket_id
            AND th.object_type = 'T'

        LEFT JOIN `{PREFIX}thread_entry` AS te
            ON te.thread_id = th.id
            AND te.id = (
                SELECT MAX(te2.id)
                FROM `{PREFIX}thread_entry` AS te2
                WHERE te2.thread_id = th.id
                  AND te2.type = 'M'
                  AND te2.user_id > 0
            )

        WHERE t.ticket_id = %s

        ORDER BY te.created DESC
        LIMIT 1
    """

    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(query, (ticket_id,))
            return cursor.fetchone()

    except pymysql.MySQLError:
        logger.exception("Ticket lookup failed")
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve ticket details."
        )

    finally:
        connection.close()


@app.get("/api/health")
def health_check():
    return {
        "status": "running",
        "service": "Day 39 AI Help Desk Agent",
        "database_configured": bool(DB_CONFIG["password"]),
        "groq_configured": bool(GROQ_KEY),
        "model": GROQ_MODEL
    }


@app.get("/api/tickets/unassigned")
def get_unassigned_tickets():
    connection = get_connection()

    try:
        with connection.cursor() as cursor:
            cursor.execute(get_unassigned_query())
            tickets = cursor.fetchall()

        for ticket in tickets:
            for field in ("created", "message_created"):
                if ticket.get(field):
                    ticket[field] = str(ticket[field])

            message = ticket.get("latest_customer_message") or ""

            ticket["latest_customer_message"] = re.sub(
                r"<[^>]+>", " ", message
            ).strip()

        return {
            "success": True,
            "count": len(tickets),
            "tickets": tickets
        }

    except pymysql.MySQLError:
        logger.exception("Unassigned ticket retrieval failed")
        raise HTTPException(
            status_code=503,
            detail="Could not retrieve unassigned tickets."
        )

    finally:
        connection.close()


@app.post("/api/tickets/{ticket_id}/draft")
def generate_ai_draft(ticket_id: int):

    if not GROQ_KEY:
        raise HTTPException(
            status_code=500,
            detail="Groq API key is missing from .env."
        )

    ticket = get_ticket(ticket_id)

    if not ticket:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found."
        )

    if ticket["staff_id"] != 0 or ticket["team_id"] != 0:
        raise HTTPException(
            status_code=409,
            detail="Ticket is no longer unassigned. Refresh the dashboard."
        )

    if str(ticket["status_state"]).lower() != "open":
        raise HTTPException(
            status_code=409,
            detail="Only open tickets can be processed."
        )

    customer_message = ticket.get("customer_message") or ""

    if not customer_message.strip():
        raise HTTPException(
            status_code=422,
            detail="No customer message found."
        )

    payload = {
        "model": GROQ_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an experienced IT help desk support agent. "
                    "Write professional, clear and concise customer-facing "
                    "responses. Use only the supplied facts. If information "
                    "is missing, ask relevant questions. Never claim an "
                    "issue is fixed unless confirmed. Never request "
                    "passwords, OTPs, API keys or secret credentials. "
                    "Return only the customer-facing response."
                )
            },
            {
                "role": "user",
                "content": (
                    f"Ticket Number: {ticket['number']}\n"
                    f"Subject: {ticket['subject']}\n"
                    f"Customer: {ticket.get('customer_name') or 'Customer'}\n"
                    f"Message: {customer_message}"
                )
            }
        ],
        "temperature": 0.3,
        "max_completion_tokens": 500
    }

    headers = {
        "Authorization": f"Bearer {GROQ_KEY}",
        "Content-Type": "application/json"
    }

    try:
        response = requests.post(
            f"{GROQ_BASE}/chat/completions",
            headers=headers,
            json=payload,
            timeout=75
        )

        if response.status_code != 200:
            try:
                error_data = response.json()
            except ValueError:
                error_data = {"message": response.text[:800]}

            logger.error(
                "Groq API error %s: %s",
                response.status_code,
                error_data
            )

            error_info = error_data.get("error", {})

            if not isinstance(error_info, dict):
                error_info = {}

            raise HTTPException(
                status_code=502,
                detail=error_info.get(
                    "message",
                    f"Groq API returned HTTP {response.status_code}."
                )
            )

        result = response.json()

        answer = (
            result.get("choices", [{}])[0]
            .get("message", {})
            .get("content")
        )

        if not isinstance(answer, str) or not answer.strip():
            raise HTTPException(
                status_code=502,
                detail="Groq returned an empty response."
            )

        logger.info(
            "Groq AI response generated for ticket %s",
            ticket["number"]
        )

        return {
            "success": True,
            "provider": "Groq",
            "model": GROQ_MODEL,
            "ticket_id": ticket["ticket_id"],
            "ticket_number": ticket["number"],
            "subject": ticket["subject"],
            "customer_name": ticket.get("customer_name"),
            "customer_email": ticket.get("customer_email"),
            "customer_message": customer_message,
            "ai_response": answer.strip(),
            "usage": result.get("usage", {}),
            "staff_url": (
                f"{OSTICKET_BASE}/scp/tickets.php"
                f"?id={ticket['ticket_id']}"
            )
        }

    except requests.RequestException:
        logger.exception("Groq API connection failed")
        raise HTTPException(
            status_code=502,
            detail="Could not connect to Groq API."
        )


app.mount(
    "/",
    StaticFiles(directory=str(FRONTEND_DIR), html=True),
    name="frontend"
)