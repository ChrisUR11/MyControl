"""Funciones de formato para montos en colones (CRC ₡) y dólares (USD $)."""

from __future__ import annotations

from app.config import CURRENCY_SYMBOL


def format_crc(amount: float | int, decimals: int = 0) -> str:
    """Formatea un monto numérico en colones costarricenses.

    Ejemplo: format_crc(12500) -> '₡12,500'
             format_crc(-4500.5, decimals=2) -> '-₡4,500.50'
    """
    sign = "-" if amount < 0 else ""
    value = abs(amount)
    if decimals > 0:
        return f"{sign}{CURRENCY_SYMBOL}{value:,.{decimals}f}"
    return f"{sign}{CURRENCY_SYMBOL}{value:,.0f}"


def format_usd(amount: float | int) -> str:
    """Formatea un monto en dólares estadounidenses con 2 decimales.

    Ejemplo: format_usd(1) -> '$1.00'
             format_usd(12.5) -> '$12.50'
    """
    sign = "-" if amount < 0 else ""
    value = abs(float(amount))
    return f"{sign}${value:,.2f}"
