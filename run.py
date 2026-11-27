
import sys
import threading
import webbrowser
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
BACKEND_DIR = PROJECT_ROOT / "backend"

# Allow Python to import the Flask app from backend/
sys.path.insert(0, str(BACKEND_DIR))

from app import create_app

app = create_app()


if __name__ == "__main__":
    url = "http://127.0.0.1:5000"

    print("\n========================================")
    print("       KAVACH-NET APPLICATION")
    print("========================================")
    print("Frontend:  " + url)
    print("Backend:   " + url + "/api")
    print("Status:    Starting...")
    print("========================================\n")

    threading.Timer(
        1.5,
        lambda: webbrowser.open(url)
    ).start()

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=False,
        use_reloader=False
    )
