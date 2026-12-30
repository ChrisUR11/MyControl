"""Servicio de movimientos financieros (gastos y entradas) por usuario.

Arquitectura en la base de datos:
- Cada usuario guarda sus movimientos en `users/{uid}/transactions/{tx_id}`.
- Se consulta únicamente por `month_key` ('YYYY-MM') y se ordena en Python,
  evitando requerir índices compuestos manuales y manteniendo lecturas rápidas.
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
from app.services.categories import PAYMENT_METHODS, get_categories_for_kind

logger = logging.getLogger(__name__)

TransactionKind = Literal["expense", "income"]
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
    """Representa un gasto o una entrada de dinero en colones (₡)."""

    id: str
    kind: TransactionKind
    amount: float
    category: str
    description: str
    payment_method: str
    tx_date: str  # 'YYYY-MM-DD'
    month_key: str  # 'YYYY-MM'
    created_iso: str = ""
    fixed_expense_id: str = ""


@dataclass(slots=True)
class MonthSummary:
    """Totales calculados para un mes específico."""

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


def parse_crc_amount(raw_value: Any) -> tuple[Optional[float], Optional[str]]:
    """Valida y convierte un monto escrito por el usuario a número positivo."""
    if raw_value is None:
        return None, "Por favor escribe el monto en colones."

    text = str(raw_value).strip()
    for ch in ("₡", ",", " ", "\u00a0"):
        text = text.replace(ch, "")

    if not text:
        return None, "Por favor escribe el monto en colones."

    try:
        amount = float(text)
    except ValueError:
        return None, "Escribe un monto válido usando solo números (por ejemplo: 12500)."

    if amount <= 0:
        return None, "El monto debe ser mayor a cero."
    if amount > 999_999_999:
        return None, "El monto ingresado es demasiado alto. Revísalo por favor."

    return round(amount, 2), None


def _validate_transaction_inputs(
    *,
    kind: str,
    amount_raw: Any,
    category: str,
    description: str,
    payment_method: str,
    tx_date: str,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    if kind not in ("expense", "income"):
        return None, "Selecciona si el movimiento es un gasto o una entrada."

    amount, amount_err = parse_crc_amount(amount_raw)
    if amount_err or amount is None:
        return None, amount_err

    clean_category = (category or "").strip()
    valid_categories = {c.name for c in get_categories_for_kind(kind)}
    if not clean_category or clean_category not in valid_categories:
        return None, "Por favor elige una categoría de la lista."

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
            "amount": amount,
            "category": clean_category,
            "description": clean_desc,
            "payment_method": clean_method,
            "tx_date": parsed_date.isoformat(),
            "month_key": month_key,
        },
        None,
    )


def _doc_to_transaction(doc_id: str, data: dict[str, Any]) -> Transaction:
    kind_raw = str(data.get("kind") or "expense")
    kind: TransactionKind = "income" if kind_raw == "income" else "expense"
    tx_date = str(data.get("tx_date") or "")
    month_key = str(data.get("month_key") or tx_date[:7])
    return Transaction(
        id=doc_id,
        kind=kind,
        amount=float(data.get("amount") or 0.0),
        category=str(data.get("category") or "Otros"),
        description=str(data.get("description") or ""),
        payment_method=str(data.get("payment_method") or PAYMENT_METHODS[0]),
        tx_date=tx_date,
        month_key=month_key,
        created_iso=str(data.get("created_iso") or ""),
        fixed_expense_id=str(data.get("fixed_expense_id") or ""),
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

    # Más recientes primero (por fecha del movimiento y luego por hora de creación)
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

    # Firestore soporta hasta 30 valores en 'in' sobre un solo campo sin índice compuesto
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
) -> ServiceResult[Transaction]:
    """Valida y registra un nuevo gasto o entrada."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    payload, err = _validate_transaction_inputs(
        kind=kind,
        amount_raw=amount_raw,
        category=category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
    )
    if err or payload is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERROR)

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
) -> ServiceResult[None]:
    """Actualiza un gasto o entrada existente."""
    if not uid or not tx_id:
        return ServiceResult(False, "No encontramos el movimiento que quieres editar.")

    payload, err = _validate_transaction_inputs(
        kind=kind,
        amount_raw=amount_raw,
        category=category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
    )
    if err or payload is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERROR)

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
