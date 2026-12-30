"""Servicio de movimientos financieros (gastos y entradas) en CRC (₡) y USD ($).

Arquitectura:
- Todos los movimientos guardan `amount` convertido a colones (`CRC ₡`) para que
  los totales del mes, gráficos, metas y predicciones sumen una misma moneda base.
- Cuando un movimiento se registra en dólares (`USD $`), se consulta el tipo de
  cambio oficial del Ministerio de Hacienda (Venta para gastos, Compra para entradas)
  y se guardan también `original_currency='USD'`, `original_amount` y `exchange_rate`.
- Todos los mensajes devueltos al usuario usan español cotidiano (sin tecnicismos).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import logging
from typing import Any, Generic, Literal, Optional, TypeVar

from google.cloud.firestore import SERVER_TIMESTAMP
from google.cloud.firestore_v1.base_query import FieldFilter

from app.firebase_client import get_firestore_client
from app.services.categories import PAYMENT_METHODS
from app.services.exchange_rate_service import get_hacienda_usd_rate

logger = logging.getLogger(__name__)

TransactionKind = Literal["expense", "income"]
CurrencyKind = Literal["CRC", "USD"]
T = TypeVar("T")

_GENERIC_SAVE_ERROR = (
    "No pudimos guardar el movimiento en este momento. Intenta de nuevo en unos segundos."
)
_GENERIC_LOAD_ERROR = (
    "No pudimos cargar tus movimientos en este momento. Intenta recargar la página."
)
_GENERIC_DELETE_ERROR = (
    "No pudimos eliminar el movimiento en este momento. Intenta de nuevo."
)


@dataclass(slots=True)
class Transaction:
    """Representa un gasto o una entrada de dinero (con soporte multi-moneda CRC/USD)."""

    id: str
    kind: TransactionKind
    amount: float  # Siempre en colones (CRC ₡)
    category: str
    description: str
    payment_method: str
    tx_date: str  # 'YYYY-MM-DD'
    month_key: str  # 'YYYY-MM'
    created_iso: str = ""
    fixed_expense_id: str = ""
    original_currency: str = "CRC"
    original_amount: float = 0.0
    exchange_rate: float = 1.0


@dataclass(slots=True)
class MonthSummary:
    """Totales calculados en colones (₡) para un mes específico."""

    total_income: float = 0.0
    total_expense: float = 0.0
    income_count: int = 0
    expense_count: int = 0

    @property
    def balance(self) -> float:
        return self.total_income - self.total_expense


@dataclass(slots=True)
class ServiceResult(Generic[T]):
    """Respuesta estándar con mensaje amigable para la interfaz."""

    ok: bool
    message: str
    data: Optional[T] = None


def parse_money_amount(
    raw_value: Any,
    currency: str = "CRC",
) -> tuple[Optional[float], Optional[str]]:
    """Valida y convierte un monto en colones o dólares a número positivo."""
    unit_word = "dólares" if currency == "USD" else "colones"
    example_txt = "1.00 o 12.50" if currency == "USD" else "12500"

    if raw_value is None:
        return None, f"Por favor escribe el monto en {unit_word}."

    text = str(raw_value).strip()
    for ch in ("₡", "$", "USD", "CRC", ",", " ", "\u00a0"):
        text = text.replace(ch, "")

    if not text:
        return None, f"Por favor escribe el monto en {unit_word}."

    try:
        amount = float(text)
    except ValueError:
        return (
            None,
            f"Escribe un monto válido usando solo números (por ejemplo: {example_txt}).",
        )

    if amount <= 0:
        return None, "El monto debe ser mayor a cero."
    if amount > 999_999_999:
        return None, "El monto ingresado es demasiado alto. Revísalo por favor."

    return round(amount, 2), None


def parse_crc_amount(raw_value: Any) -> tuple[Optional[float], Optional[str]]:
    """Atajo compatible para validar montos en colones."""
    return parse_money_amount(raw_value, "CRC")


async def _resolve_currency_conversion(
    *,
    kind: str,
    currency: str,
    raw_amount: Any,
    custom_rate_raw: Any = None,
) -> tuple[Optional[tuple[float, str, float, float]], Optional[str]]:
    """Devuelve (amount_crc, original_currency, original_amount, exchange_rate) o error."""
    norm_curr = "USD" if str(currency or "CRC").upper() == "USD" else "CRC"
    parsed_amt, amt_err = parse_money_amount(raw_amount, norm_curr)
    if amt_err or parsed_amt is None:
        return None, amt_err

    if norm_curr == "CRC":
        return (parsed_amt, "CRC", parsed_amt, 1.0), None

    # Moneda USD: usar tasa personalizada si se indicó o consultar Hacienda
    rate: Optional[float] = None
    if custom_rate_raw is not None and str(custom_rate_raw).strip() != "":
        r_val, r_err = parse_money_amount(custom_rate_raw, "CRC")
        if r_err or r_val is None:
            return None, "El tipo de cambio ingresado no es válido."
        rate = r_val
    else:
        quote = await get_hacienda_usd_rate()
        if quote is not None:
            rate = quote.rate_for_kind(kind)

    if rate is None or rate <= 0:
        return (
            None,
            "En este momento no pudimos consultar el tipo de cambio de Hacienda. "
            "Intenta de nuevo en unos segundos.",
        )

    crc_amount = round(parsed_amt * rate, 2)
    return (crc_amount, "USD", parsed_amt, round(rate, 2)), None


def _validate_common_fields(
    *,
    kind: str,
    category: str,
    description: str,
    payment_method: str,
    tx_date: str,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    if kind not in ("expense", "income"):
        return None, "Selecciona si el movimiento es un gasto o una entrada."

    clean_category = (category or "").strip()
    if not clean_category:
        return None, "Por favor elige una categoría de la lista."
    if len(clean_category) > 50:
        return None, "El nombre de la categoría es demasiado largo."

    clean_method = (payment_method or "").strip() or PAYMENT_METHODS[0]
    if clean_method not in PAYMENT_METHODS:
        clean_method = PAYMENT_METHODS[0]

    clean_date = (tx_date or "").strip()
    try:
        parsed_date = datetime.strptime(clean_date, "%Y-%m-%d").date()
    except ValueError:
        return None, "Por favor selecciona una fecha válida."

    clean_desc = (description or "").strip()
    if len(clean_desc) > 120:
        return None, "La descripción es muy larga (máximo 120 caracteres)."

    month_key = f"{parsed_date.year:04d}-{parsed_date.month:02d}"
    return (
        {
            "kind": kind,
            "category": clean_category,
            "description": clean_desc,
            "payment_method": clean_method,
            "tx_date": parsed_date.isoformat(),
            "month_key": month_key,
        },
        None,
    )


def _validate_transaction_inputs(
    *,
    kind: str,
    amount_raw: Any,
    category: str,
    description: str,
    payment_method: str,
    tx_date: str,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    """Validación síncrona en colones (usada para verificaciones rápidas)."""
    amount, amount_err = parse_crc_amount(amount_raw)
    if amount_err or amount is None:
        return None, amount_err

    base, err = _validate_common_fields(
        kind=kind,
        category=category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
    )
    if err or base is None:
        return None, err

    return (
        {
            **base,
            "amount": amount,
            "original_currency": "CRC",
            "original_amount": amount,
            "exchange_rate": 1.0,
        },
        None,
    )


def _doc_to_transaction(doc_id: str, data: dict[str, Any]) -> Transaction:
    kind_raw = str(data.get("kind") or "expense")
    kind: TransactionKind = "income" if kind_raw == "income" else "expense"
    tx_date = str(data.get("tx_date") or "")
    month_key = str(data.get("month_key") or tx_date[:7])
    amt_crc = float(data.get("amount") or 0.0)
    orig_curr = str(data.get("original_currency") or "CRC").upper()
    if orig_curr not in ("CRC", "USD"):
        orig_curr = "CRC"
    orig_amt = float(data.get("original_amount") or amt_crc)
    rate = float(data.get("exchange_rate") or 1.0)

    return Transaction(
        id=doc_id,
        kind=kind,
        amount=amt_crc,
        category=str(data.get("category") or "Otros"),
        description=str(data.get("description") or ""),
        payment_method=str(data.get("payment_method") or PAYMENT_METHODS[0]),
        tx_date=tx_date,
        month_key=month_key,
        created_iso=str(data.get("created_iso") or ""),
        fixed_expense_id=str(data.get("fixed_expense_id") or ""),
        original_currency=orig_curr,
        original_amount=orig_amt,
        exchange_rate=rate,
    )


def _user_tx_collection(uid: str):
    db = get_firestore_client()
    return db.collection("users").document(uid).collection("transactions")


def _list_month_sync(
    uid: str,
    month_key: str,
    kind: Optional[TransactionKind] = None,
) -> list[Transaction]:
    query = _user_tx_collection(uid).where(
        filter=FieldFilter("month_key", "==", month_key)
    )
    items: list[Transaction] = []
    for snap in query.stream():
        tx = _doc_to_transaction(snap.id, snap.to_dict() or {})
        if kind is None or tx.kind == kind:
            items.append(tx)

    items.sort(key=lambda t: (t.tx_date, t.created_iso), reverse=True)
    return items


async def list_month_transactions(
    uid: str,
    month_key: str,
    kind: Optional[TransactionKind] = None,
) -> ServiceResult[list[Transaction]]:
    """Obtiene los movimientos del mes del usuario sin bloquear la interfaz."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.", [])

    try:
        items = await asyncio.to_thread(_list_month_sync, uid, month_key, kind)
        return ServiceResult(True, "", items)
    except Exception:
        logger.exception("Error al listar movimientos uid=%s mes=%s", uid, month_key)
        return ServiceResult(False, _GENERIC_LOAD_ERROR, [])


def _list_multi_months_sync(
    uid: str,
    month_keys: list[str],
) -> dict[str, list[Transaction]]:
    grouped: dict[str, list[Transaction]] = {mk: [] for mk in month_keys}
    if not month_keys:
        return grouped

    for start in range(0, len(month_keys), 30):
        chunk = month_keys[start : start + 30]
        query = _user_tx_collection(uid).where(
            filter=FieldFilter("month_key", "in", chunk)
        )
        for snap in query.stream():
            tx = _doc_to_transaction(snap.id, snap.to_dict() or {})
            if tx.month_key in grouped:
                grouped[tx.month_key].append(tx)

    for mk in grouped:
        grouped[mk].sort(key=lambda t: (t.tx_date, t.created_iso), reverse=True)
    return grouped


async def list_multi_month_transactions(
    uid: str,
    month_keys: list[str],
) -> ServiceResult[dict[str, list[Transaction]]]:
    """Obtiene varios meses en una sola lectura para gráficos y proyecciones."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.", {})

    try:
        grouped = await asyncio.to_thread(_list_multi_months_sync, uid, month_keys)
        return ServiceResult(True, "", grouped)
    except Exception:
        logger.exception("Error al listar historial mensual uid=%s", uid)
        return ServiceResult(False, _GENERIC_LOAD_ERROR, {})


def _create_tx_sync(uid: str, payload: dict[str, Any]) -> Transaction:
    now_iso = datetime.now(timezone.utc).isoformat()
    doc_ref = _user_tx_collection(uid).document()
    record = {
        **payload,
        "created_iso": now_iso,
        "created_at": SERVER_TIMESTAMP,
        "updated_at": SERVER_TIMESTAMP,
    }
    doc_ref.set(record)
    return _doc_to_transaction(doc_ref.id, record)


async def create_transaction(
    uid: str,
    *,
    kind: TransactionKind,
    amount_raw: Any,
    category: str,
    description: str,
    payment_method: str,
    tx_date: str,
    fixed_expense_id: str = "",
    currency: str = "CRC",
    custom_rate_raw: Any = None,
) -> ServiceResult[Transaction]:
    """Valida, convierte (si es USD usando Hacienda) y registra un gasto o entrada."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    conv, conv_err = await _resolve_currency_conversion(
        kind=kind,
        currency=currency,
        raw_amount=amount_raw,
        custom_rate_raw=custom_rate_raw,
    )
    if conv_err or conv is None:
        return ServiceResult(False, conv_err or _GENERIC_SAVE_ERROR)

    base, err = _validate_common_fields(
        kind=kind,
        category=category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
    )
    if err or base is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERROR)

    crc_amount, orig_curr, orig_amt, rate = conv
    payload: dict[str, Any] = {
        **base,
        "amount": crc_amount,
        "original_currency": orig_curr,
        "original_amount": orig_amt,
        "exchange_rate": rate,
    }
    if fixed_expense_id:
        payload["fixed_expense_id"] = fixed_expense_id.strip()

    try:
        tx = await asyncio.to_thread(_create_tx_sync, uid, payload)
        noun = "Entrada registrada" if kind == "income" else "Gasto registrado"
        return ServiceResult(True, f"¡{noun} correctamente!", tx)
    except Exception:
        logger.exception("Error al crear movimiento uid=%s", uid)
        return ServiceResult(False, _GENERIC_SAVE_ERROR)


def _update_tx_sync(uid: str, tx_id: str, payload: dict[str, Any]) -> None:
    doc_ref = _user_tx_collection(uid).document(tx_id)
    doc_ref.set(
        {
            **payload,
            "updated_at": SERVER_TIMESTAMP,
        },
        merge=True,
    )


async def update_transaction(
    uid: str,
    tx_id: str,
    *,
    kind: TransactionKind,
    amount_raw: Any,
    category: str,
    description: str,
    payment_method: str,
    tx_date: str,
    currency: str = "CRC",
    custom_rate_raw: Any = None,
) -> ServiceResult[None]:
    """Actualiza un gasto o entrada existente (en CRC o USD)."""
    if not uid or not tx_id:
        return ServiceResult(False, "No encontramos el movimiento que quieres editar.")

    conv, conv_err = await _resolve_currency_conversion(
        kind=kind,
        currency=currency,
        raw_amount=amount_raw,
        custom_rate_raw=custom_rate_raw,
    )
    if conv_err or conv is None:
        return ServiceResult(False, conv_err or _GENERIC_SAVE_ERROR)

    base, err = _validate_common_fields(
        kind=kind,
        category=category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
    )
    if err or base is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERROR)

    crc_amount, orig_curr, orig_amt, rate = conv
    payload = {
        **base,
        "amount": crc_amount,
        "original_currency": orig_curr,
        "original_amount": orig_amt,
        "exchange_rate": rate,
    }

    try:
        await asyncio.to_thread(_update_tx_sync, uid, tx_id, payload)
        return ServiceResult(True, "Cambios guardados correctamente.")
    except Exception:
        logger.exception("Error al actualizar movimiento uid=%s id=%s", uid, tx_id)
        return ServiceResult(False, _GENERIC_SAVE_ERROR)


def _delete_tx_sync(uid: str, tx_id: str) -> None:
    _user_tx_collection(uid).document(tx_id).delete()


async def delete_transaction(uid: str, tx_id: str) -> ServiceResult[None]:
    """Elimina un gasto o entrada del usuario."""
    if not uid or not tx_id:
        return ServiceResult(False, "No encontramos el movimiento que quieres eliminar.")

    try:
        await asyncio.to_thread(_delete_tx_sync, uid, tx_id)
        return ServiceResult(True, "Movimiento eliminado.")
    except Exception:
        logger.exception("Error al eliminar movimiento uid=%s id=%s", uid, tx_id)
        return ServiceResult(False, _GENERIC_DELETE_ERROR)


def summarize_month(transactions: list[Transaction]) -> MonthSummary:
    """Calcula totales de entradas, gastos y disponible a partir de una lista."""
    summary = MonthSummary()
    for tx in transactions:
        if tx.kind == "income":
            summary.total_income += tx.amount
            summary.income_count += 1
        else:
            summary.total_expense += tx.amount
            summary.expense_count += 1
    return summary
