"""Start HerPill:  python app.py   then open http://127.0.0.1:5000"""
import os

from dotenv import load_dotenv

load_dotenv()

from herpill import create_app  # noqa: E402  (settings must be loaded first)

app = create_app()

if __name__ == "__main__":
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", 5000)))
