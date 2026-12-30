"""Configuración central de MyControl (desarrollo local y producción en la nube).

Lee las variables desde `.env` en local o desde las variables de entorno
del servidor en la nube (Render, Cloud Run, Railway, etc.).
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carga las variables del archivo .env si existe (en la nube usa variables del sistema)
load_dotenv(BASE_DIR / ".env")

APP_NAME = "MyControl"
CURRENCY_CODE = "CRC"
CURRENCY_SYMBOL = "₡"

# Opción A (local): ruta al archivo JSON de cuenta de servicio
FIREBASE_CREDENTIALS_PATH = os.getenv(
    "FIREBASE_CREDENTIALS_PATH",
    "secrets/serviceAccountKey.json",
)

# Opción B (nube / producción): contenido completo del JSON (texto JSON o Base64)
FIREBASE_CREDENTIALS_JSON = os.getenv("FIREBASE_CREDENTIALS_JSON", "").strip()

FIREBASE_WEB_API_KEY = os.getenv("FIREBASE_WEB_API_KEY", "").strip()

APP_STORAGE_SECRET = os.getenv("APP_STORAGE_SECRET", "dev-only-change-me")

# Los servicios en la nube inyectan automáticamente la variable PORT
_cloud_port = os.getenv("PORT")
APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(_cloud_port or os.getenv("APP_PORT", "8080"))

# En la nube (cuando PORT existe) desactivamos reload por defecto para mayor estabilidad
_default_reload = "false" if _cloud_port else "true"
APP_RELOAD = os.getenv("APP_RELOAD", _default_reload).lower() == "true"


def resolve_credentials_path() -> Path:
    """Devuelve la ruta absoluta al archivo local de credenciales de Firebase."""
    path = Path(FIREBASE_CREDENTIALS_PATH)
    if not path.is_absolute():
        path = BASE_DIR / path
    return path
