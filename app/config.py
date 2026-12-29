"""Configuración central de MyControl.

Lee las variables desde el archivo `.env` para mantener credenciales
fuera del código fuente y de GitHub.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carga las variables del archivo .env ubicado en la raíz del proyecto
load_dotenv(BASE_DIR / ".env")

APP_NAME = "MyControl"
CURRENCY_CODE = "CRC"
CURRENCY_SYMBOL = "₡"

FIREBASE_CREDENTIALS_PATH = os.getenv(
    "FIREBASE_CREDENTIALS_PATH",
    "secrets/serviceAccountKey.json",
)
FIREBASE_WEB_API_KEY = os.getenv("FIREBASE_WEB_API_KEY", "")

APP_STORAGE_SECRET = os.getenv("APP_STORAGE_SECRET", "dev-only-change-me")
APP_PORT = int(os.getenv("APP_PORT", "8080"))
APP_RELOAD = os.getenv("APP_RELOAD", "true").lower() == "true"


def resolve_credentials_path() -> Path:
    """Devuelve la ruta absoluta al archivo de credenciales de Firebase."""
    path = Path(FIREBASE_CREDENTIALS_PATH)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path
