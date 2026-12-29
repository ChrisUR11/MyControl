"""Manejo de la sesión del usuario en el navegador con NiceGUI."""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import app

from app.services.auth_service import UserSession

_SESSION_KEY = "auth_user"


def get_current_user() -> Optional[UserSession]:
    """Devuelve el usuario que inició sesión en este navegador, o None."""
    raw = app.storage.user.get(_SESSION_KEY)
    if not isinstance(raw, dict):
        return None

    uid = str(raw.get("uid") or "").strip()
    email = str(raw.get("email") or "").strip()
    name = str(raw.get("name") or "").strip()
    if not uid or not email:
        return None

    return UserSession(
        uid=uid,
        email=email,
        name=name or email.split("@")[0].capitalize(),
    )


def save_user_session(user: UserSession) -> None:
    """Guarda los datos básicos del usuario en la sesión cifrada del navegador."""
    app.storage.user[_SESSION_KEY] = user.to_dict()


def clear_user_session() -> None:
    """Cierra la sesión actual del navegador."""
    app.storage.user.pop(_SESSION_KEY, None)


def redirect_if_unauthenticated() -> Optional[RedirectResponse]:
    """Si no hay sesión iniciada, redirige a '/acceso' antes de dibujar la página."""
    if get_current_user() is None:
        return RedirectResponse("/acceso")
    return None
