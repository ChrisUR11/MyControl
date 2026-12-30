"""Utilidades de fechas y meses en español para mostrar al usuario."""

from __future__ import annotations

from datetime import date, datetime

MONTH_NAMES_ES: dict[int, str] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

MONTH_SHORT_ES: dict[int, str] = {
    1: "ene",
    2: "feb",
    3: "mar",
    4: "abr",
    5: "may",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "sep",
    10: "oct",
    11: "nov",
    12: "dic",
}


def today_iso() -> str:
    """Devuelve la fecha local de hoy en formato 'YYYY-MM-DD'."""
    return date.today().isoformat()


def current_month_key() -> str:
    """Devuelve el mes actual en formato 'YYYY-MM'."""
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def shift_month_key(month_key: str, delta_months: int) -> str:
    """Suma o resta meses a una clave 'YYYY-MM'."""
    year_str, month_str = month_key.split("-")
    total_months = int(year_str) * 12 + (int(month_str) - 1) + delta_months
    new_year = total_months // 12
    new_month = (total_months % 12) + 1
    return f"{new_year:04d}-{new_month:02d}"


def format_month_label(month_key: str) -> str:
    """Convierte '2026-12' en 'Diciembre 2026'."""
    try:
        year_str, month_str = month_key.split("-")
        month_name = MONTH_NAMES_ES.get(int(month_str), month_str)
        return f"{month_name} {int(year_str)}"
    except Exception:
        return month_key


def format_short_month_label(month_key: str) -> str:
    """Convierte '2026-12' en 'Dic 26' para ejes de gráficos compactos."""
    try:
        year_str, month_str = month_key.split("-")
        short_m = MONTH_SHORT_ES.get(int(month_str), month_str).capitalize()
        return f"{short_m} {year_str[2:]}"
    except Exception:
        return month_key


def recent_month_keys(end_month_key: str, count: int = 6) -> list[str]:
    """Devuelve una lista ordenada del mes más antiguo al más reciente."""
    return [shift_month_key(end_month_key, i) for i in range(-(count - 1), 1)]


def format_short_date(iso_date: str) -> str:
    """Convierte '2026-12-28' en '28 dic 2026'."""
    try:
        parsed = datetime.strptime(iso_date, "%Y-%m-%d").date()
        short_m = MONTH_SHORT_ES.get(parsed.month, "")
        return f"{parsed.day} {short_m} {parsed.year}"
    except Exception:
        return iso_date
