"""Cross-platform production entry point; HTTPS terminates at the host proxy."""
import os

from waitress import serve

from clubhub import create_app

if __name__ == "__main__":
    serve(create_app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8000")))
