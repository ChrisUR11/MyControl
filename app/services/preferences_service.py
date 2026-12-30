"""Servicio de personalización y preferencias por usuario.

Guarda en el documento `users/{uid}`:
- Nombre visible (`display_name`)
- Apariencia (`dark_mode` y `accent_color`)
- Metas mensuales en colones (`monthly_budget` y `monthly_savings_goal`)
- Categorías propias de gastos y entradas (`custom_expense_categories`, `custom_income_categories`)

Todos los mensajes devueltos a la persona usuaria son claros y sin tecnicismos.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
import logging
from typing import Any, Optional

from google.cloud.firestore import SERVER_TIMESTAMP

from app.firebase_client import get_firestore_client
from app.services.categories import (
    CategoryItem,
    EXPENSE_CATEGORIES,
    INCOME_CATEGORIES,
)
from app.services.transaction_service import ServiceResult

logger = logging.getLogger(__name__)

ACCENT_PALETTE: list[tuple[str, str, str]] = [
    ("emerald", "Esmeralda", "#059669"),
    ("ocean", "Océano", "#0284c7"),
    ("indigo", "Índigo", "#4f46e5"),
    ("amber", "Ámbar", "#d97706"),
    ("coral", "Coral", "#e11d48"),
]

CUSTOM_CATEGORY_ICONS: list[tuple[str, str]] = [
    ("pets", "Mascotas"),
    ("local_cafe", "Café / Comida"),
    ("fitness_center", "Deporte"),
    ("flight", "Viajes"),
    ("child_care", "Familia"),
    ("sports_esports", "Juegos / Hobby"),
    ("checkroom", "Ropa"),
    ("build", "Mantenimiento"),
    ("bolt", "Servicios"),
    ("menu_book", "Libros / Cursos"),
    ("volunteer_activism", "Donación / Ayuda"),
    ("savings", "Ahorro / Meta"),
]

_VALID_ACCENT_KEYS = {k for k, _, _ in ACCENT_PALETTE}
_ACCENT_HEX_BY_KEY = {k: hx for k, _, hx in ACCENT_PALETTE}
_VALID_ICON_NAMES = {ic for ic, _ in CUSTOM_CATEGORY_ICONS}

_GENERIC_PREFS_ERR = (
    "No pudimos guardar tus preferencias en este momento. Intenta de nuevo en unos segundos."
)


@dataclass(slots=True)
class UserPreferences:
    """Preferencias completas de visualización, metas y categorías del usuario."""

    display_name: str = ""
    dark_mode: bool = False
    accent_key: str = "emerald"
    monthly_budget: float = 0.0
    monthly_savings_goal: float = 0.0
    custom_expense_categories: list[CategoryItem] = field(default_factory=list)
    custom_income_categories: list[CategoryItem] = field(default_factory=list)

    @property
    def accent_hex(self) -> str:
        return _ACCENT_HEX_BY_KEY.get(self.accent_key, "#059669")

    def to_cache_dict(self) -> dict[str, Any]:
        """Diccionario ligero para caché instantánea en la sesión del navegador."""
        return {
            "display_name": self.display_name,
            "dark_mode": self.dark_mode,
            "accent_key": self.accent_key,
            "monthly_budget": self.monthly_budget,
            "monthly_savings_goal": self.monthly_savings_goal,
            "custom_expense_categories": [
                {"name": c.name, "icon": c.icon}
                for c in self.custom_expense_categories
            ],
            "custom_income_categories": [
                {"name": c.name, "icon": c.icon}
                for c in self.custom_income_categories
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> UserPreferences:
        accent = str(data.get("accent_key") or "emerald")
        if accent not in _VALID_ACCENT_KEYS:
            accent = "emerald"

        def _parse_cats(raw_list: Any) -> list[CategoryItem]:
            if not isinstance(raw_list, list):
                return []
            out: list[CategoryItem] = []
            for entry in raw_list:
                if isinstance(entry, dict):
                    nm = str(entry.get("name") or "").strip()
                    ic = str(entry.get("icon") or "label").strip()
                    if nm:
                        out.append(CategoryItem(nm, ic))
            return out

        try:
            budget = max(0.0, float(data.get("monthly_budget") or 0.0))
        except (TypeError, ValueError):
            budget = 0.0

        try:
            goal = max(0.0, float(data.get("monthly_savings_goal") or 0.0))
        except (TypeError, ValueError):
            goal = 0.0

        return cls(
            display_name=str(data.get("display_name") or "").strip(),
            dark_mode=bool(data.get("dark_mode", False)),
            accent_key=accent,
            monthly_budget=round(budget, 2),
            monthly_savings_goal=round(goal, 2),
            custom_expense_categories=_parse_cats(
                data.get("custom_expense_categories")
            ),
            custom_income_categories=_parse_cats(
                data.get("custom_income_categories")
            ),
        )


def merge_categories(
    kind: str,
    prefs: Optional[UserPreferences],
) -> list[CategoryItem]:
    """Combina las categorías base con las personalizadas del usuario (sin duplicados)."""
    base = list(INCOME_CATEGORIES if kind == "income" else EXPENSE_CATEGORIES)
    if prefs is None:
        return base

    custom = (
        prefs.custom_income_categories
        if kind == "income"
        else prefs.custom_expense_categories
    )
    existing_lower = {c.name.lower() for c in base}
    insert_at = max(0, len(base) - 1)  # Antes de 'Otros gastos' / 'Otras entradas'
    added: list[CategoryItem] = []
    for item in custom:
        if item.name.lower() not in existing_lower:
            added.append(item)
            existing_lower.add(item.name.lower())

    return base[:insert_at] + added + base[insert_at:]


def resolve_category_icon(
    kind: str,
    category_name: str,
    prefs: Optional[UserPreferences] = None,
) -> str:
    """Obtiene el ícono de una categoría (incluyendo las creadas por el usuario)."""
    for item in merge_categories(kind, prefs):
        if item.name.lower() == (category_name or "").strip().lower():
            return item.icon
    return "trending_up" if kind == "income" else "trending_down"


def parse_optional_goal_amount(raw_value: Any) -> tuple[Optional[float], Optional[str]]:
    """Convierte un tope o meta opcional (vacío o 0 desactiva la meta)."""
    if raw_value is None:
        return 0.0, None
    text = str(raw_value).strip()
    for ch in ("₡", ",", " ", "\u00a0"):
        text = text.replace(ch, "")
    if not text:
        return 0.0, None
    try:
        val = float(text)
    except ValueError:
        return None, "Escribe un monto válido usando solo números (o déjalo en 0)."
    if val < 0:
        return None, "El monto no puede ser negativo."
    if val > 999_999_999:
        return None, "El monto ingresado es demasiado alto. Revísalo por favor."
    return round(val, 2), None


def _user_doc(uid: str):
    return get_firestore_client().collection("users").document(uid)


def _load_prefs_sync(uid: str) -> UserPreferences:
    snap = _user_doc(uid).get()
    if not snap.exists:
        return UserPreferences()
    return UserPreferences.from_dict(snap.to_dict() or {})


async def load_user_preferences(uid: str) -> ServiceResult[UserPreferences]:
    """Lee las preferencias guardadas del usuario."""
    if not uid:
        return ServiceResult(
            False, "Tu sesión expiró. Vuelve a iniciar sesión.", UserPreferences()
        )
    try:
        prefs = await asyncio.to_thread(_load_prefs_sync, uid)
        return ServiceResult(True, "", prefs)
    except Exception:
        logger.exception("Error al cargar preferencias uid=%s", uid)
        return ServiceResult(
            False,
            "No pudimos cargar tus preferencias guardadas.",
            UserPreferences(),
        )


def _save_fields_sync(uid: str, fields: dict[str, Any]) -> None:
    _user_doc(uid).set(
        {
            **fields,
            "updated_at": SERVER_TIMESTAMP,
        },
        merge=True,
    )


async def save_profile_and_appearance(
    uid: str,
    *,
    display_name: str,
    dark_mode: bool,
    accent_key: str,
) -> ServiceResult[dict[str, Any]]:
    """Guarda nombre, modo claro/oscuro y color favorito."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    clean_name = (display_name or "").strip()
    if len(clean_name) < 2:
        return ServiceResult(False, "Escribe un nombre de al menos 2 letras.")
    if len(clean_name) > 50:
        return ServiceResult(False, "El nombre es muy largo (máximo 50 caracteres).")

    safe_accent = accent_key if accent_key in _VALID_ACCENT_KEYS else "emerald"
    payload = {
        "display_name": clean_name,
        "dark_mode": bool(dark_mode),
        "accent_key": safe_accent,
    }
    try:
        await asyncio.to_thread(_save_fields_sync, uid, payload)
        return ServiceResult(True, "¡Apariencia y perfil actualizados!", payload)
    except Exception:
        logger.exception("Error al guardar apariencia uid=%s", uid)
        return ServiceResult(False, _GENERIC_PREFS_ERR)


async def save_monthly_goals(
    uid: str,
    *,
    budget_raw: Any,
    savings_goal_raw: Any,
) -> ServiceResult[dict[str, float]]:
    """Guarda el presupuesto mensual de gastos y la meta de ahorro."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    budget, b_err = parse_optional_goal_amount(budget_raw)
    if b_err or budget is None:
        return ServiceResult(False, b_err or _GENERIC_PREFS_ERR)

    goal, g_err = parse_optional_goal_amount(savings_goal_raw)
    if g_err or goal is None:
        return ServiceResult(False, g_err or _GENERIC_PREFS_ERR)

    payload = {
        "monthly_budget": budget,
        "monthly_savings_goal": goal,
    }
    try:
        await asyncio.to_thread(_save_fields_sync, uid, payload)
        return ServiceResult(True, "¡Tus metas mensuales quedaron guardadas!", payload)
    except Exception:
        logger.exception("Error al guardar metas uid=%s", uid)
        return ServiceResult(False, _GENERIC_PREFS_ERR)


async def add_custom_category(
    uid: str,
    *,
    kind: str,
    name: str,
    icon: str,
    current_prefs: UserPreferences,
) -> ServiceResult[list[CategoryItem]]:
    """Agrega una categoría personalizada validando que no esté repetida."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")
    if kind not in ("expense", "income"):
        return ServiceResult(False, "Elige si la categoría es de gastos o de entradas.")

    clean_name = (name or "").strip()
    if len(clean_name) < 2:
        return ServiceResult(
            False, "Escribe un nombre de al menos 2 letras para la categoría."
        )
    if len(clean_name) > 36:
        return ServiceResult(
            False, "El nombre de la categoría es muy largo (máximo 36 caracteres)."
        )

    all_existing = {c.name.lower() for c in merge_categories(kind, current_prefs)}
    if clean_name.lower() in all_existing:
        return ServiceResult(
            False, f"Ya tienes una categoría llamada «{clean_name}»."
        )

    current_custom = list(
        current_prefs.custom_income_categories
        if kind == "income"
        else current_prefs.custom_expense_categories
    )
    if len(current_custom) >= 20:
        return ServiceResult(
            False, "Alcanzaste el máximo de 20 categorías personalizadas en esta lista."
        )

    safe_icon = icon if icon in _VALID_ICON_NAMES else CUSTOM_CATEGORY_ICONS[0][0]
    updated_list = [*current_custom, CategoryItem(clean_name, safe_icon)]

    field_name = (
        "custom_income_categories"
        if kind == "income"
        else "custom_expense_categories"
    )
    serialized = [{"name": c.name, "icon": c.icon} for c in updated_list]

    try:
        await asyncio.to_thread(_save_fields_sync, uid, {field_name: serialized})
        return ServiceResult(
            True, f"Categoría «{clean_name}» agregada.", updated_list
        )
    except Exception:
        logger.exception("Error al agregar categoría personalizada uid=%s", uid)
        return ServiceResult(False, _GENERIC_PREFS_ERR)


async def remove_custom_category(
    uid: str,
    *,
    kind: str,
    category_name: str,
    current_prefs: UserPreferences,
) -> ServiceResult[list[CategoryItem]]:
    """Quita una categoría personalizada de la lista del usuario."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    current_custom = list(
        current_prefs.custom_income_categories
        if kind == "income"
        else current_prefs.custom_expense_categories
    )
    updated_list = [
        c for c in current_custom if c.name.lower() != category_name.strip().lower()
    ]
    field_name = (
        "custom_income_categories"
        if kind == "income"
        else "custom_expense_categories"
    )
    serialized = [{"name": c.name, "icon": c.icon} for c in updated_list]

    try:
        await asyncio.to_thread(_save_fields_sync, uid, {field_name: serialized})
        return ServiceResult(
            True, f"Categoría «{category_name}» eliminada.", updated_list
        )
    except Exception:
        logger.exception("Error al eliminar categoría personalizada uid=%s", uid)
        return ServiceResult(False, _GENERIC_PREFS_ERR)
