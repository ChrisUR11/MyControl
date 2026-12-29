"""Conexión segura con Firebase Admin SDK y Cloud Firestore.

Este módulo se encarga de inicializar Firebase una sola vez y exponer
una función `get_firestore_client()` para que el resto de la app pueda
leer y escribir datos en Firestore.
"""

from __future__ import annotations

from typing import Optional

import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore import Client as FirestoreClient

from app.config import resolve_credentials_path

_db: Optional[FirestoreClient] = None


def is_firebase_configured() -> bool:
    """Verifica si el archivo de credenciales de Firebase existe."""
    return resolve_credentials_path().is_file()


def get_firestore_client() -> FirestoreClient:
    """Devuelve el cliente de Firestore, inicializando Firebase si hace falta."""
    global _db
    if _db is not None:
        return _db

    cred_path = resolve_credentials_path()
    if not cred_path.is_file():
        raise FileNotFoundError(
            f"No se encontró el archivo de credenciales de Firebase en: {cred_path}\n"
            "Descárgalo desde Firebase Console -> Configuración del proyecto -> "
            "Cuentas de servicio -> Generar nueva clave privada."
        )

    if not firebase_admin._apps:
        cred = credentials.Certificate(str(cred_path))
        firebase_admin.initialize_app(cred)

    _db = firestore.client()
    return _db


def check_firebase_connection() -> tuple[bool, str]:
    """Prueba de diagnóstico para mostrar en pantalla si Firestore está listo."""
    if not is_firebase_configured():
        return (
            False,
            f"Pendiente: falta el archivo {resolve_credentials_path().name} en la carpeta secrets/.",
        )

    try:
        client = get_firestore_client()
        return (
            True,
            f"Firebase conectado correctamente (proyecto: {client.project}).",
        )
    except Exception as exc:
        return False, f"Error al conectar con Firebase: {exc}"
