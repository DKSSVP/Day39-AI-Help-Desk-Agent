import os
import requests
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

API_KEY = os.getenv("GROQ_API_KEY", "").strip()

BASE_URL = os.getenv(
    "GROQ_BASE_URL",
    "https://api.groq.com/openai/v1"
).strip().rstrip("/")

MODEL = os.getenv(
    "GROQ_MODEL",
    "openai/gpt-oss-120b"
).strip()


def test_groq():
    print("\n========== GROQ CONNECTION TEST ==========\n")

    if not API_KEY:
        print("FAILED: Groq API key is missing.")
        return

    if not MODEL:
        print("FAILED: Groq model is missing.")
        return

    endpoint = f"{BASE_URL}/chat/completions"

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a professional IT help desk assistant. "
                    "Respond clearly, politely, and briefly."
                )
            },
            {
                "role": "user",
                "content": (
                    "A customer cannot log in to their company account. "
                    "Provide a short, professional support response."
                )
            }
        ],
        "temperature": 0.3,
        "max_tokens": 300
    }

    print(f"Model: {MODEL}")
    print("Sending request to Groq...")

    try:
        response = requests.post(
            endpoint,
            headers=headers,
            json=payload,
            timeout=60
        )

        print(f"HTTP Status: {response.status_code}")

        if response.status_code != 200:
            print("FAILED: Groq API request was unsuccessful.")
            print("Response:", response.text[:1500])
            return

        result = response.json()

        answer = (
            result.get("choices", [{}])[0]
            .get("message", {})
            .get("content")
        )

        if not answer:
            print("FAILED: No assistant response received.")
            print("Response structure:", list(result.keys()))
            return

        print("\nSUCCESS: Groq connection established.")
        print("\nGroq AI Response:")
        print("-" * 50)
        print(answer)
        print("-" * 50)

        usage = result.get("usage", {})
        print("\nToken Usage:", usage)

    except requests.exceptions.Timeout:
        print("FAILED: Groq request timed out.")

    except requests.exceptions.RequestException as error:
        print("FAILED: Network request error:", str(error))

    except (ValueError, KeyError, IndexError, TypeError) as error:
        print("FAILED: Could not process API response:", str(error))


if __name__ == "__main__":
    test_groq()