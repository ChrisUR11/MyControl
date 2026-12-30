"""Servicio de tipo de cambio dólar (USD -> CRC) con la API oficial de Hacienda CR.

Fuente oficial:
    https://api.hacienda.go.cr/indicadores/tc/dolar

Regla financiera aplicada:
- Para **gastos** y **gastos fijos** en dólares usamos el tipo de cambio de **VENTA**
  (lo que cobra el banco en colones por cada dólar consumido).
- Para **entradas** en dólares usamos el tipo de cambio de **COMPRA**
  (lo que paga el banco en colones al recibir dólares).
- Incluye caché en memoria de 30 minutos para que la interfaz responda al instante.
"""

from __future__ import annotations

from dataclasses import dataclass
import logging
import time
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

HACIENDA_USD_URL = "https://api.hacienda.go.cr/indicadores/tc/dolar"
_CACHE_TTL_SECONDS = 1800.0  # 30 minutos


@dataclass(slots=True)
class ExchangeRateQuote:
    """Cotización de compra y venta del dólar frente al colón."""

    sell: float  # Venta (para gastos en USD)
    buy: float  # Compra (para entradas en USD)
    rate_date: str
    is_live: bool = True

    def rate_for_kind(self, kind: str) -> float:
        """Devuelve venta para gastos y compra para entradas."""
        return self.buy if kind == "income" else self.sell

    def label_for_kind(self, kind: str) -> str:
        """Texto amigable indicando si aplica compra o venta."""
        word = "Compra" if kind == "income" else "Venta"
        val = self.rate_for_kind(kind)
        return f"₡{val:,.2f} ({word} Hacienda)"


_cached_quote: Optional[ExchangeRateQuote] = None
_cached_at: float = 0.0


def get_cached_usd_rate() -> Optional[ExchangeRateQuote]:
    """Devuelve la última cotización guardada en memoria si existe."""
    return _cached_quote


async def get_hacienda_usd_rate(force_refresh: bool = False) -> Optional[ExchangeRateQuote]:
    """Consulta el tipo de cambio oficial del dólar en el Ministerio de Hacienda."""
    global _cached_quote, _cached_at

    now = time.monotonic()
    if (
        not force_refresh
        and _cached_quote is not None
        and (now - _cached_at) < _CACHE_TTL_SECONDS
    ):
        return _cached_quote

    try:
        async with httpx.AsyncClient(timeout=6.0) as client:
            resp = await client.get(HACIENDA_USD_URL)
            resp.raise_for_status()
            payload = resp.json()

        venta_info = payload.get("venta") or {}
        compra_info = payload.get("compra") or {}
        sell_val = float(venta_info.get("valor") or 0.0)
        buy_val = float(compra_info.get("valor") or 0.0)
        fecha_str = str(
            venta_info.get("fecha") or compra_info.get("fecha") or ""
        ).strip()

        if sell_val <= 0 or buy_val <= 0:
            raise ValueError("Valores de tipo de cambio no válidos en respuesta.")

        quote = ExchangeRateQuote(
            sell=round(sell_val, 2),
            buy=round(buy_val, 2),
            rate_date=fecha_str,
            is_live=True,
        )
        _cached_quote = quote
        _cached_at = now
        return quote
    except Exception:
        logger.exception("No se pudo obtener el tipo de cambio desde Hacienda")
        if _cached_quote is not None:
            return ExchangeRateQuote(
                sell=_cached_quote.sell,
                buy=_cached_quote.buy,
                rate_date=_cached_quote.rate_date,
                is_live=False,
            )
        return None
