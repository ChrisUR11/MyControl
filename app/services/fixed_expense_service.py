"""Servicio de gastos fijos mensuales por usuario.

Arquitectura y sincronización:
- Cada usuario guarda sus plantillas de pagos recurrentes en
  `users/{uid}/fixed_expenses/{fixed_id}`.
- Al marcar un gasto fijo como pagado en un mes ('YYYY-MM'), se registra
  automáticamente un gasto real en `users/{uid}/transactions` vinculado con
  `fixed_expense_id`. Así el gasto impacta de inmediato el disponible del mes
  sin tener que anotarlo dos veces, y si se elimina en Gastos vuelve a quedar
  pendiente automáticamente.
- Todos los mensajes usan lenguaje cotidiano y amigable (sin tecnicismos).
"""

from __future__ import annotations

import asyncio
import calendar
from dataclasses import dataclass
from datetime import date, datetime, timezone
import logging
from typing import Any, Literal, Optional

from google.cloud.firestore import SERVER_TIMESTAMP

from app.firebase_client import get_firestore_client
from app.services.categories import EXPENSE_CATEGORIES, PAYMENT_METHODS
from app.services.transaction_service import (
    ServiceResult,
    Transaction,
    create_transaction,
    delete_transaction,
    parse_crc_amount,
)
from app.utils.dates import current_month_key

logger = logging.getLogger(__name__)

FixedStatusKind = Literal["paid", "overdue", "due_today", "due_soon", "upcoming", "paused"]

_GENERIC_LOAD_ERR = (
    "No pudimos cargar tus gastos fijos en este momento. Intenta recargar la página."
)
_GENERIC_SAVE_ERR = (
    "No pudimos guardar el gasto fijo en este momento. Intenta de nuevo en unos segundos."
)
_GENERIC_DELETE_ERR = (
    "No pudimos eliminar el gasto fijo en este momento. Intenta de nuevo."
)


@dataclass(slots=True)
class FixedExpense:
    """Representa un compromiso mensual recurrente (alquiler, servicios, etc.)."""

    id: str
    name: str
    amount: float
    category: str
    payment_method: str
    due_day: int  # 1..31
    notes: str = ""
    active: bool = True
    created_iso: str = ""


@dataclass(slots=True)
class FixedExpenseMonthStatus:
    """Estado calculado de un gasto fijo dentro de un mes específico."""

    item: FixedExpense
    status: FixedStatusKind
    status_label: str
    due_date_iso: str
    paid_transaction: Optional[Transaction] = None


@dataclass(slots=True)
class FixedMonthOverview:
    """Totales de compromisos fijos para un mes dado."""

    total_committed: float = 0.0
    total_paid_expected: float = 0.0
    total_paid_actual: float = 0.0
    total_pending: float = 0.0
    active_count: int = 0
    paid_count: int = 0
    pending_count: int = 0


def clamp_due_date(month_key: str, due_day: int) -> date:
    """Calcula la fecha real de vencimiento en un mes (ej. día 31 en febrero -> 28/29)."""
    year_str, month_str = month_key.split("-")
    year, month = int(year_str), int(month_str)
    last_day = calendar.monthrange(year, month)[1]
    safe_day = max(1, min(int(due_day), last_day))
    return date(year, month, safe_day)


def parse_due_day(raw_day: Any) -> tuple[Optional[int], Optional[str]]:
    """Valida que el día de cobro sea un número entre 1 y 31."""
    if raw_day is None or str(raw_day).strip() == "":
        return None, "Indica el día del mes en que suele cobrarse (del 1 al 31)."
    try:
        day = int(str(raw_day).strip())
    except ValueError:
        return None, "Escribe un número de día válido entre 1 y 31."
    if day < 1 or day > 31:
        return None, "El día de pago debe estar entre 1 y 31."
    return day, None


def _validate_fixed_inputs(
    *,
    name: str,
    amount_raw: Any,
    category: str,
    payment_method: str,
    due_day_raw: Any,
    notes: str,
    active: bool,
) -> tuple[Optional[dict[str, Any]], Optional[str]]:
    clean_name = (name or "").strip()
    if not clean_name:
        return None, "Escribe un nombre para identificar este gasto fijo (ej. Alquiler)."
    if len(clean_name) > 80:
        return None, "El nombre es muy largo (máximo 80 caracteres)."

    amount, amt_err = parse_crc_amount(amount_raw)
    if amt_err or amount is None:
        return None, amt_err

    clean_cat = (category or "").strip()
    if not clean_cat:
        return None, "Por favor elige una categoría de la lista."
    if len(clean_cat) > 50:
        return None, "El nombre de la categoría es demasiado largo."

    clean_method = (payment_method or "").strip() or PAYMENT_METHODS[0]
    if clean_method not in PAYMENT_METHODS:
        clean_method = PAYMENT_METHODS[0]

    due_day, day_err = parse_due_day(due_day_raw)
    if day_err or due_day is None:
        return None, day_err

    clean_notes = (notes or "").strip()
    if len(clean_notes) > 120:
        return None, "La nota es muy larga (máximo 120 caracteres)."

    return (
        {
            "name": clean_name,
            "amount": amount,
            "category": clean_cat,
            "payment_method": clean_method,
            "due_day": due_day,
            "notes": clean_notes,
            "active": bool(active),
        },
        None,
    )


def _doc_to_fixed(doc_id: str, data: dict[str, Any]) -> FixedExpense:
    return FixedExpense(
        id=doc_id,
        name=str(data.get("name") or "Gasto fijo"),
        amount=float(data.get("amount") or 0.0),
        category=str(data.get("category") or EXPENSE_CATEGORIES[0].name),
        payment_method=str(data.get("payment_method") or PAYMENT_METHODS[0]),
        due_day=max(1, min(31, int(data.get("due_day") or 1))),
        notes=str(data.get("notes") or ""),
        active=bool(data.get("active", True)),
        created_iso=str(data.get("created_iso") or ""),
    )


def _fixed_collection(uid: str):
    db = get_firestore_client()
    return db.collection("users").document(uid).collection("fixed_expenses")


def _list_fixed_sync(uid: str) -> list[FixedExpense]:
    items = [
        _doc_to_fixed(snap.id, snap.to_dict() or {})
        for snap in _fixed_collection(uid).stream()
    ]
    items.sort(key=lambda item: (not item.active, item.due_day, item.name.lower()))
    return items


async def list_fixed_expenses(uid: str) -> ServiceResult[list[FixedExpense]]:
    """Lista todos los gastos fijos configurados por el usuario."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.", [])
    try:
        items = await asyncio.to_thread(_list_fixed_sync, uid)
        return ServiceResult(True, "", items)
    except Exception:
        logger.exception("Error al listar gastos fijos uid=%s", uid)
        return ServiceResult(False, _GENERIC_LOAD_ERR, [])


def _create_fixed_sync(uid: str, payload: dict[str, Any]) -> FixedExpense:
    now_iso = datetime.now(timezone.utc).isoformat()
    doc_ref = _fixed_collection(uid).document()
    record = {
        **payload,
        "created_iso": now_iso,
        "created_at": SERVER_TIMESTAMP,
        "updated_at": SERVER_TIMESTAMP,
    }
    doc_ref.set(record)
    return _doc_to_fixed(doc_ref.id, record)


async def create_fixed_expense(
    uid: str,
    *,
    name: str,
    amount_raw: Any,
    category: str,
    payment_method: str,
    due_day_raw: Any,
    notes: str = "",
    active: bool = True,
) -> ServiceResult[FixedExpense]:
    """Crea un nuevo gasto fijo mensual."""
    if not uid:
        return ServiceResult(False, "Tu sesión expiró. Vuelve a iniciar sesión.")

    payload, err = _validate_fixed_inputs(
        name=name,
        amount_raw=amount_raw,
        category=category,
        payment_method=payment_method,
        due_day_raw=due_day_raw,
        notes=notes,
        active=active,
    )
    if err or payload is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERR)

    try:
        created = await asyncio.to_thread(_create_fixed_sync, uid, payload)
        return ServiceResult(True, "¡Gasto fijo guardado correctamente!", created)
    except Exception:
        logger.exception("Error al crear gasto fijo uid=%s", uid)
        return ServiceResult(False, _GENERIC_SAVE_ERR)


def _update_fixed_sync(uid: str, fixed_id: str, payload: dict[str, Any]) -> None:
    _fixed_collection(uid).document(fixed_id).set(
        {
            **payload,
            "updated_at": SERVER_TIMESTAMP,
        },
        merge=True,
    )


async def update_fixed_expense(
    uid: str,
    fixed_id: str,
    *,
    name: str,
    amount_raw: Any,
    category: str,
    payment_method: str,
    due_day_raw: Any,
    notes: str = "",
    active: bool = True,
) -> ServiceResult[None]:
    """Actualiza un gasto fijo existente."""
    if not uid or not fixed_id:
        return ServiceResult(False, "No encontramos el gasto fijo que quieres editar.")

    payload, err = _validate_fixed_inputs(
        name=name,
        amount_raw=amount_raw,
        category=category,
        payment_method=payment_method,
        due_day_raw=due_day_raw,
        notes=notes,
        active=active,
    )
    if err or payload is None:
        return ServiceResult(False, err or _GENERIC_SAVE_ERR)

    try:
        await asyncio.to_thread(_update_fixed_sync, uid, fixed_id, payload)
        return ServiceResult(True, "Gasto fijo actualizado.")
    except Exception:
        logger.exception("Error al actualizar gasto fijo uid=%s id=%s", uid, fixed_id)
        return ServiceResult(False, _GENERIC_SAVE_ERR)


async def set_fixed_expense_active(
    uid: str,
    fixed_id: str,
    active: bool,
) -> ServiceResult[None]:
    """Pausa o reactiva un gasto fijo sin borrarlo."""
    if not uid or not fixed_id:
        return ServiceResult(False, "No encontramos el gasto fijo seleccionado.")
    try:
        await asyncio.to_thread(_update_fixed_sync, uid, fixed_id, {"active": active})
        msg = (
            "Gasto fijo reactivado."
            if active
            else "Gasto fijo pausado temporalmente."
        )
        return ServiceResult(True, msg)
    except Exception:
        logger.exception("Error al cambiar estado de gasto fijo uid=%s id=%s", uid, fixed_id)
        return ServiceResult(False, _GENERIC_SAVE_ERR)


def _delete_fixed_sync(uid: str, fixed_id: str) -> None:
    _fixed_collection(uid).document(fixed_id).delete()


async def delete_fixed_expense(uid: str, fixed_id: str) -> ServiceResult[None]:
    """Elimina la plantilla de un gasto fijo (conservando pagos históricos ya hechos)."""
    if not uid or not fixed_id:
        return ServiceResult(False, "No encontramos el gasto fijo que quieres eliminar.")
    try:
        await asyncio.to_thread(_delete_fixed_sync, uid, fixed_id)
        return ServiceResult(True, "Gasto fijo eliminado.")
    except Exception:
        logger.exception("Error al eliminar gasto fijo uid=%s id=%s", uid, fixed_id)
        return ServiceResult(False, _GENERIC_DELETE_ERR)


async def record_fixed_payment(
    uid: str,
    fixed: FixedExpense,
    *,
    amount_raw: Any,
    payment_method: str,
    tx_date: str,
    extra_note: str = "",
) -> ServiceResult[Transaction]:
    """Registra el pago del gasto fijo creando su movimiento real en Gastos."""
    description = fixed.name
    if extra_note.strip():
        description = f"{fixed.name} ({extra_note.strip()})"

    res = await create_transaction(
        uid,
        kind="expense",
        amount_raw=amount_raw,
        category=fixed.category,
        description=description,
        payment_method=payment_method,
        tx_date=tx_date,
        fixed_expense_id=fixed.id,
    )
    if res.ok:
        return ServiceResult(
            True,
            f"¡Pago de «{fixed.name}» registrado en tus gastos del mes!",
            res.data,
        )
    return res


async def undo_fixed_payment(uid: str, paid_tx_id: str) -> ServiceResult[None]:
    """Revierte un pago fijo quitando el movimiento vinculado del mes."""
    res = await delete_transaction(uid, paid_tx_id)
    if res.ok:
        return ServiceResult(True, "Se deshizo el pago y volvió a quedar pendiente.")
    return res


def build_fixed_month_report(
    fixed_items: list[FixedExpense],
    month_transactions: list[Transaction],
    month_key: str,
    reference_today: Optional[date] = None,
) -> tuple[list[FixedExpenseMonthStatus], FixedMonthOverview]:
    """Cruza los gastos fijos con los movimientos reales del mes para armar el estado."""
    today = reference_today or date.today()
    cur_m_key = f"{today.year:04d}-{today.month:02d}"

    # Mapa fixed_expense_id -> transacción pagada en ese mes (si hubiera varias, toma la más reciente)
    paid_by_fixed_id: dict[str, Transaction] = {}
    for tx in month_transactions:
        if tx.kind == "expense" and tx.fixed_expense_id:
            if tx.fixed_expense_id not in paid_by_fixed_id:
                paid_by_fixed_id[tx.fixed_expense_id] = tx

    statuses: list[FixedExpenseMonthStatus] = []
    overview = FixedMonthOverview()

    for item in fixed_items:
        due_dt = clamp_due_date(month_key, item.due_day)
        due_iso = due_dt.isoformat()
        paid_tx = paid_by_fixed_id.get(item.id)

        if not item.active and paid_tx is None:
            statuses.append(
                FixedExpenseMonthStatus(
                    item=item,
                    status="paused",
                    status_label="Pausado",
                    due_date_iso=due_iso,
                    paid_transaction=None,
                )
            )
            continue

        overview.active_count += 1
        overview.total_committed += item.amount

        if paid_tx is not None:
            overview.paid_count += 1
            overview.total_paid_expected += item.amount
            overview.total_paid_actual += paid_tx.amount
            statuses.append(
                FixedExpenseMonthStatus(
                    item=item,
                    status="paid",
                    status_label="Pagado",
                    due_date_iso=due_iso,
                    paid_transaction=paid_tx,
                )
            )
            continue

        overview.pending_count += 1
        overview.total_pending += item.amount

        if month_key < cur_m_key:
            st: FixedStatusKind = "overdue"
            lbl = f"Quedó pendiente · Día {due_dt.day}"
        elif month_key > cur_m_key:
            st = "upcoming"
            lbl = f"Programado · Día {due_dt.day}"
        else:
            days_left = (due_dt - today).days
            if days_left < 0:
                st = "overdue"
                atraso = abs(days_left)
                dia_txt = "día" if atraso == 1 else "días"
                lbl = f"Venció hace {atraso} {dia_txt}"
            elif days_left == 0:
                st = "due_today"
                lbl = "Vence hoy"
            elif days_left <= 4:
                st = "due_soon"
                dia_txt = "día" if days_left == 1 else "días"
                lbl = f"Vence en {days_left} {dia_txt}"
            else:
                st = "upcoming"
                lbl = f"Día {due_dt.day} de este mes"

        statuses.append(
            FixedExpenseMonthStatus(
                item=item,
                status=st,
                status_label=lbl,
                due_date_iso=due_iso,
                paid_transaction=None,
            )
        )

    # Orden intuitivo: primero urgentes/pendientes por día de cobro, luego pagados, al final pausados
    priority = {
        "overdue": 0,
        "due_today": 1,
        "due_soon": 2,
        "upcoming": 3,
        "paid": 4,
        "paused": 5,
    }
    statuses.sort(
        key=lambda s: (priority.get(s.status, 9), s.item.due_day, s.item.name.lower())
    )
    return statuses, overview
