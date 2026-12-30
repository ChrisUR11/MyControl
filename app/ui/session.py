"""Manejo de la sesión y preferencias en caché del usuario en NiceGUI."""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import app

from app.services.auth_service import UserSession
from app.services.preferences_service import UserPreferences

_SESSION_KEY = "auth_user"
_PREFS_CACHE_KEY = "user_prefs"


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


def update_session_user_name(new_name: str) -> None:
    """Actualiza el nombre mostrado en la sesión activa sin cerrar sesión."""
    user = get_current_user()
    if user is not None and new_name.strip():
        user.name = new_name.strip()
        save_user_session(user)


def get_cached_preferences() -> UserPreferences:
    """Obtiene las preferencias de tema/categorías en caché de sesión (instantáneo)."""
    raw = app.storage.user.get(_PREFS_CACHE_KEY)
    if isinstance(raw, dict):
        return UserPreferences.from_dict(raw)
    return UserPreferences()


def has_cached_preferences() -> bool:
    """Indica si ya se cargaron las preferencias en esta sesión."""
    return isinstance(app.storage.user.get(_PREFS_CACHE_KEY), dict)


def save_cached_preferences(prefs: UserPreferences) -> None:
    """Guarda las preferencias en la sesión del navegador para aplicarlas sin parpadeo."""
    app.storage.user[_PREFS_CACHE_KEY] = prefs.to_cache_dict()
    if prefs.display_name:
        update_session_user_name(prefs.display_name)


def clear_user_session() -> None:
    """Cierra la sesión actual del navegador y limpia preferencias en caché."""
    app.storage.user.pop(_SESSION_KEY, None)
    app.storage.user.pop(_PREFS_CACHE_KEY, None)


def redirect_if_unauthenticated() -> Optional[RedirectResponse]:
    """Si no hay sesión iniciada, redirige a '/acceso' antes de dibujar la página."""
    if get_current_user() is None:
        return RedirectResponse("/acceso")
    return None
