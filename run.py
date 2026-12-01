"""QSPARK development entry point."""

import os
from dotenv import load_dotenv
load_dotenv()  # loads .env from the current working directory

from app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    debug = os.environ.get("FLASK_DEBUG", "0") == "1"
    app.run(host="0.0.0.0", port=port, debug=debug)
