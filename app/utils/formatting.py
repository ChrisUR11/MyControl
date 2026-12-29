"""Funciones de formato para montos en colones costarricenses (CRC ₡)."""

from __future__ import annotations

from app.config import CURRENCY_SYMBOL


def format_crc(amount: float | int, decimals: int = 0) -> str:
    """Formatea un monto numérico en colones.

    Ejemplo: format_crc(12500) -> '₡12,500'
             format_crc(-4500.5, decimals=2) -> '-₡4,500.50'
    """
    sign = "-" if amount < 0 else ""
    value = abs(amount)
    if decimals > 0:
        return f"{sign}{CURRENCY_SYMBOL}{value:,.{decimals}f}"
    return f"{sign}{CURRENCY_SYMBOL}{value:,.0f}"
