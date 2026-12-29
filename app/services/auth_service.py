"""Servicio de cuentas de usuario (registro, inicio de sesión y recuperación).

Importante:
- Ningún mensaje devuelto al usuario contiene términos técnicos.
- Los detalles técnicos solo se registran en consola para diagnóstico interno.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
import re
from typing import Optional

from google.cloud.firestore import SERVER_TIMESTAMP
import httpx

from app.config import CURRENCY_CODE, FIREBASE_WEB_API_KEY
from app.firebase_client import get_firestore_client, is_firebase_configured

logger = logging.getLogger(__name__)

_IDENTITY_BASE_URL = "https://identitytoolkit.googleapis.com/v1"
_EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

# Traducción amigable de todos los códigos posibles de autenticación
_FRIENDLY_AUTH_ERRORS: dict[str, str] = {
    "EMAIL_EXISTS": "Ya existe una cuenta con ese correo. Intenta iniciar sesión.",
    "EMAIL_NOT_FOUND": "El correo o la contraseña no coinciden. Revísalos e intenta de nuevo.",
    "INVALID_PASSWORD": "El correo o la contraseña no coinciden. Revísalos e intenta de nuevo.",
    "INVALID_LOGIN_CREDENTIALS": "El correo o la contraseña no coinciden. Revísalos e intenta de nuevo.",
    "INVALID_EMAIL": "Escribe un correo electrónico válido (por ejemplo: nombre@correo.com).",
    "MISSING_EMAIL": "Por favor escribe tu correo electrónico.",
    "MISSING_PASSWORD": "Por favor escribe tu contraseña.",
    "WEAK_PASSWORD": "La contraseña es muy corta. Usa al menos 6 caracteres.",
    "USER_DISABLED": "Esta cuenta se encuentra desactivada temporalmente.",
    "TOO_MANY_ATTEMPTS_TRY_LATER": (
        "Hiciste varios intentos seguidos. Espera unos minutos antes de volver a intentar."
    ),
    "OPERATION_NOT_ALLOWED": (
        "El registro con correo y contraseña aún no está habilitado. Intenta más tarde."
    ),
    "NETWORK_REQUEST_FAILED": (
        "No pudimos conectarnos. Revisa tu conexión a internet e intenta de nuevo."
    ),
}

_GENERIC_ERROR_MSG = (
    "En este momento no pudimos completar la solicitud. Intenta de nuevo en unos segundos."
)


@dataclass(slots=True)
class PasswordRuleStatus:
    """Estado de cumplimiento de un requisito individual de contraseña."""

    key: str
    label: str
    passed: bool


def evaluate_password_rules(password: str) -> list[PasswordRuleStatus]:
    """Evalúa en tiempo real los 5 requisitos de seguridad de la contraseña."""
    return [
        PasswordRuleStatus(
            key="min_length",
            label="Mínimo 6 caracteres",
            passed=len(password) >= 6,
        ),
        PasswordRuleStatus(
            key="uppercase",
            label="Al menos una letra mayúscula (A-Z)",
            passed=any(ch.isupper() for ch in password),
        ),
        PasswordRuleStatus(
            key="lowercase",
            label="Al menos una letra minúscula (a-z)",
            passed=any(ch.islower() for ch in password),
        ),
        PasswordRuleStatus(
            key="digit",
            label="Al menos un número (0-9)",
            passed=any(ch.isdigit() for ch in password),
        ),
        PasswordRuleStatus(
            key="special",
            label="Al menos un carácter especial (!@#$%...)",
            passed=any(not ch.isalnum() and not ch.isspace() for ch in password),
        ),
    ]


def is_password_strong(password: str) -> bool:
    """Indica si la contraseña cumple todos los requisitos."""
    return all(rule.passed for rule in evaluate_password_rules(password))


@dataclass(slots=True)
class UserSession:
    """Datos básicos del usuario autenticado para guardar en su sesión."""

    uid: str
    email: str
    name: str

    def to_dict(self) -> dict[str, str]:
        return {"uid": self.uid, "email": self.email, "name": self.name}


@dataclass(slots=True)
class AuthResult:
    """Resultado amigable de cualquier operación de cuenta."""

    ok: bool
    message: str
    user: Optional[UserSession] = None


def _translate_error_code(raw_message: str) -> str:
    """Convierte un código interno en un mensaje claro para la persona usuaria."""
    if not raw_message:
        return _GENERIC_ERROR_MSG
    code = raw_message.split(":")[0].strip().upper()
    return _FRIENDLY_AUTH_ERRORS.get(code, _GENERIC_ERROR_MSG)


def _validate_email(email: str) -> Optional[str]:
    if not email:
        return "Por favor escribe tu correo electrónico."
    if not _EMAIL_REGEX.match(email):
        return "Escribe un correo electrónico válido (por ejemplo: nombre@correo.com)."
    return None


def _ensure_service_ready() -> Optional[str]:
    if not FIREBASE_WEB_API_KEY or FIREBASE_WEB_API_KEY == "tu_web_api_key_aqui":
        logger.error("Falta configurar FIREBASE_WEB_API_KEY en el archivo .env")
        return _GENERIC_ERROR_MSG
    if not is_firebase_configured():
        logger.error("Falta el archivo de credenciales de Firebase en secrets/")
        return _GENERIC_ERROR_MSG
    return None


def _ensure_user_profile(uid: str, email: str, fallback_name: str) -> str:
    """Crea o lee el perfil del usuario en la base de datos y devuelve su nombre."""
    try:
        db = get_firestore_client()
        doc_ref = db.collection("users").document(uid)
        snapshot = doc_ref.get()

        if snapshot.exists:
            data = snapshot.to_dict() or {}
            saved_name = str(data.get("display_name") or "").strip()
            if saved_name:
                return saved_name

        clean_name = fallback_name.strip() or email.split("@")[0].capitalize()
        doc_ref.set(
            {
                "display_name": clean_name,
                "email": email,
                "currency": CURRENCY_CODE,
                "updated_at": SERVER_TIMESTAMP,
                **({"created_at": SERVER_TIMESTAMP} if not snapshot.exists else {}),
            },
            merge=True,
        )
        return clean_name
    except Exception:
        logger.exception("No se pudo sincronizar el perfil del usuario uid=%s", uid)
        return fallback_name.strip() or email.split("@")[0].capitalize()


async def register_user(
    name: str,
    email: str,
    password: str,
    password_confirm: str,
) -> AuthResult:
    """Registra una nueva cuenta de usuario con validaciones amigables."""
    clean_name = name.strip()
    clean_email = email.strip().lower()

    if not clean_name:
        return AuthResult(False, "Por favor escribe tu nombre.")
    if len(clean_name) < 2:
        return AuthResult(False, "Escribe un nombre de al menos 2 letras.")

    email_error = _validate_email(clean_email)
    if email_error:
        return AuthResult(False, email_error)

    if not password:
        return AuthResult(False, "Por favor elige una contraseña.")
    if not is_password_strong(password):
        return AuthResult(
            False,
            "Tu contraseña aún no cumple todos los requisitos marcados en la lista.",
        )
    if password != password_confirm:
        return AuthResult(False, "Las contraseñas no coinciden. Revísalas por favor.")

    ready_error = _ensure_service_ready()
    if ready_error:
        return AuthResult(False, ready_error)

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{_IDENTITY_BASE_URL}/accounts:signUp",
                params={"key": FIREBASE_WEB_API_KEY},
                json={
                    "email": clean_email,
                    "password": password,
                    "returnSecureToken": True,
                },
            )

            if resp.status_code != 200:
                raw_err = resp.json().get("error", {}).get("message", "")
                logger.warning("Fallo en registro (%s): %s", clean_email, raw_err)
                return AuthResult(False, _translate_error_code(raw_err))

            payload = resp.json()
            uid = payload["localId"]
            id_token = payload.get("idToken", "")

            if id_token:
                await client.post(
                    f"{_IDENTITY_BASE_URL}/accounts:update",
                    params={"key": FIREBASE_WEB_API_KEY},
                    json={
                        "idToken": id_token,
                        "displayName": clean_name,
                        "returnSecureToken": False,
                    },
                )

        final_name = await asyncio.to_thread(
            _ensure_user_profile, uid, clean_email, clean_name
        )
        return AuthResult(
            ok=True,
            message=f"¡Bienvenido, {final_name}! Tu cuenta ya está lista.",
            user=UserSession(uid=uid, email=clean_email, name=final_name),
        )
    except httpx.RequestError:
        logger.exception("Error de red al registrar usuario")
        return AuthResult(
            False,
            "No pudimos conectarnos. Revisa tu conexión a internet e intenta de nuevo.",
        )
    except Exception:
        logger.exception("Error inesperado al registrar usuario")
        return AuthResult(False, _GENERIC_ERROR_MSG)


async def login_user(email: str, password: str) -> AuthResult:
    """Inicia sesión con correo y contraseña."""
    clean_email = email.strip().lower()

    email_error = _validate_email(clean_email)
    if email_error:
        return AuthResult(False, email_error)

    if not password:
        return AuthResult(False, "Por favor escribe tu contraseña.")

    ready_error = _ensure_service_ready()
    if ready_error:
        return AuthResult(False, ready_error)

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{_IDENTITY_BASE_URL}/accounts:signInWithPassword",
                params={"key": FIREBASE_WEB_API_KEY},
                json={
                    "email": clean_email,
                    "password": password,
                    "returnSecureToken": True,
                },
            )

            if resp.status_code != 200:
                raw_err = resp.json().get("error", {}).get("message", "")
                logger.warning("Fallo de inicio de sesión (%s): %s", clean_email, raw_err)
                return AuthResult(False, _translate_error_code(raw_err))

            payload = resp.json()
            uid = payload["localId"]
            auth_name = str(payload.get("displayName") or "").strip()

        final_name = await asyncio.to_thread(
            _ensure_user_profile, uid, clean_email, auth_name
        )
        return AuthResult(
            ok=True,
            message=f"¡Qué gusto verte de nuevo, {final_name}!",
            user=UserSession(uid=uid, email=clean_email, name=final_name),
        )
    except httpx.RequestError:
        logger.exception("Error de red al iniciar sesión")
        return AuthResult(
            False,
            "No pudimos conectarnos. Revisa tu conexión a internet e intenta de nuevo.",
        )
    except Exception:
        logger.exception("Error inesperado al iniciar sesión")
        return AuthResult(False, _GENERIC_ERROR_MSG)


async def send_password_reset(email: str) -> AuthResult:
    """Envía un correo para restablecer la contraseña."""
    clean_email = email.strip().lower()
    email_error = _validate_email(clean_email)
    if email_error:
        return AuthResult(False, email_error)

    ready_error = _ensure_service_ready()
    if ready_error:
        return AuthResult(False, ready_error)

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(
                f"{_IDENTITY_BASE_URL}/accounts:sendOobCode",
                params={"key": FIREBASE_WEB_API_KEY},
                json={
                    "requestType": "PASSWORD_RESET",
                    "email": clean_email,
                },
            )

            # Por privacidad y claridad, si el correo no existe o funciona,
            # damos una respuesta clara sin exponer errores internos.
            if resp.status_code != 200:
                raw_err = resp.json().get("error", {}).get("message", "")
                code = raw_err.split(":")[0].strip().upper()
                if code != "EMAIL_NOT_FOUND":
                    logger.warning("Fallo al enviar recuperación (%s): %s", clean_email, raw_err)
                    return AuthResult(False, _translate_error_code(raw_err))

        return AuthResult(
            ok=True,
            message=(
                "Si el correo está registrado, recibirás un enlace en tu bandeja "
                "para crear una nueva contraseña."
            ),
        )
    except httpx.RequestError:
        logger.exception("Error de red al solicitar recuperación de contraseña")
        return AuthResult(
            False,
            "No pudimos conectarnos. Revisa tu conexión a internet e intenta de nuevo.",
        )
    except Exception:
        logger.exception("Error inesperado en recuperación de contraseña")
        return AuthResult(False, _GENERIC_ERROR_MSG)
