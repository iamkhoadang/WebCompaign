import logging
import os
from datetime import timedelta


class Config:
    secret_key = os.getenv("FLASK_SECRET_KEY")
    if not secret_key:
        secret_key = "development-only-change-me"
        logging.warning("FLASK_SECRET_KEY is not set; using an unsafe development fallback.")

    SECRET_KEY = secret_key
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False  # Set True when the application is served over HTTPS.
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
