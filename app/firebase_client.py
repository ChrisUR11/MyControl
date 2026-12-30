"""Conexión segura con Firebase Admin SDK y Cloud Firestore.

Soporta dos modos de autenticación del servidor:
1. En la nube: variable de entorno `FIREBASE_CREDENTIALS_JSON` (JSON directo o Base64).
2. En local: archivo `secrets/serviceAccountKey.json`.
"""

from __future__ import annotations

import base64
import json
from typing import Any, Optional

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import Client as FirestoreClient

from app.config import FIREBASE_CREDENTIALS_JSON, resolve_credentials_path

_db: Optional[FirestoreClient] = None


def _parse_credentials_json(raw_value: str) -> dict[str, Any]:
    """Interpreta el JSON de credenciales desde texto directo o Base64."""
    text = raw_value.strip()
    if not text.startswith("{"):
        decoded = base64.b64decode(text).decode("utf-8")
        data = json.loads(decoded)
    else:
        data = json.loads(text)

    if isinstance(data, dict) and isinstance(data.get("private_key"), str):
        data["private_key"] = data["private_key"].replace("\\n", "\n")
    return data


def is_firebase_configured() -> bool:
    """Verifica si existen credenciales configuradas (por variable o por archivo)."""
    if FIREBASE_CREDENTIALS_JSON:
        return True
    return resolve_credentials_path().is_file()


def get_firestore_client() -> FirestoreClient:
    """Devuelve el cliente de Firestore, inicializando Firebase una sola vez."""
    global _db
    if _db is not None:
        return _db

    if not firebase_admin._apps:
        if FIREBASE_CREDENTIALS_JSON:
            cert_dict = _parse_credentials_json(FIREBASE_CREDENTIALS_JSON)
            cred = credentials.Certificate(cert_dict)
        else:
            cred_path = resolve_credentials_path()
            if not cred_path.is_file():
                raise FileNotFoundError(
                    f"No se encontró el archivo de credenciales en: {cred_path} "
                    "ni la variable FIREBASE_CREDENTIALS_JSON."
                )
            cred = credentials.Certificate(str(cred_path))

        firebase_admin.initialize_app(cred)

    _db = firestore.client()
    return _db
