import threading
import time
import urllib.request
import webbrowser

import uvicorn


HOST = "127.0.0.1"
PORT = 8002

DASHBOARD_URL = f"http://{HOST}:{PORT}"
HEALTH_URL = f"{DASHBOARD_URL}/api/health"


def open_dashboard_when_ready():
    print("Waiting for AI Help Desk Agent to start...")

    for attempt in range(60):
        try:
            with urllib.request.urlopen(
                HEALTH_URL,
                timeout=2
            ) as response:

                if response.status == 200:
                    print("AI Help Desk Agent started successfully.")
                    print(f"Opening dashboard: {DASHBOARD_URL}")

                    webbrowser.open(DASHBOARD_URL)
                    return

        except Exception:
            time.sleep(0.5)

    print("Dashboard startup timed out.")
    print(f"Open manually: {DASHBOARD_URL}")


if __name__ == "__main__":

    print("=" * 55)
    print("       DAY 39 - AI HELP DESK AGENT")
    print("=" * 55)

    print("Starting FastAPI server...")

    browser_thread = threading.Thread(
        target=open_dashboard_when_ready,
        daemon=True
    )

    browser_thread.start()

    uvicorn.run(
        "backend.main:app",
        host=HOST,
        port=PORT,
        reload=False
    )