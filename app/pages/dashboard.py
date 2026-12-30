"""Página principal (Inicio / Resumen financiero real por mes)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.categories import get_category_icon
from app.services.transaction_service import (
    Transaction,
    list_month_transactions,
    summarize_month,
)
from app.ui.layout import app_layout
from app.ui.session import get_current_user, redirect_if_unauthenticated
from app.utils.dates import (
    current_month_key,
    format_month_label,
    format_short_date,
    shift_month_key,
)
from app.utils.formatting import format_crc


def register_dashboard_page() -> None:
    """Registra la ruta '/' del panel principal (protegida con sesión)."""

    @ui.page("/")
    def index() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None
        greeting_name = user.name

        state: dict[str, Any] = {
            "month_key": current_month_key(),
            "loading": True,
            "error": "",
            "transactions": [],
        }

        with app_layout("Inicio", "/"):
            # Encabezado con saludo y selector de mes
            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label(
                        f"¡Hola, {greeting_name}!"
                        if greeting_name
                        else "Resumen general"
                    ).classes("text-2xl font-bold text-slate-900")
                    ui.label(
                        "Aquí tienes el panorama real de tus finanzas."
                    ).classes("text-sm text-slate-500")

                with ui.row().classes(
                    "items-center gap-1 bg-white border border-slate-200 rounded-xl px-2 py-1 shadow-sm"
                ):
                    async def prev_month() -> None:
                        state["month_key"] = shift_month_key(state["month_key"], -1)
                        await load_summary()

                    async def next_month() -> None:
                        state["month_key"] = shift_month_key(state["month_key"], 1)
                        await load_summary()

                    ui.button(icon="chevron_left", on_click=prev_month).props(
                        "flat round dense size=sm"
                    ).classes("text-slate-600")
                    month_lbl = ui.label(
                        format_month_label(state["month_key"])
                    ).classes(
                        "text-sm font-semibold text-slate-800 min-w-[130px] text-center"
                    )
                    ui.button(icon="chevron_right", on_click=next_month).props(
                        "flat round dense size=sm"
                    ).classes("text-slate-600")

            # Tarjetas KPI responsivas (1 col en cel, 3 col en compu)
            with ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-3 gap-4"
            ):
                balance_lbl, balance_sub_lbl = _kpi_card(
                    "Disponible del mes",
                    format_crc(0),
                    "Calculando...",
                    "account_balance",
                    "text-slate-900",
                    "bg-slate-100",
                )
                income_lbl, income_sub_lbl = _kpi_card(
                    "Entradas",
                    format_crc(0),
                    "0 entradas",
                    "trending_up",
                    "text-emerald-700",
                    "bg-emerald-50",
                )
                expense_lbl, expense_sub_lbl = _kpi_card(
                    "Gastos",
                    format_crc(0),
                    "0 gastos",
                    "trending_down",
                    "text-rose-700",
                    "bg-rose-50",
                )

            # Botones de acción rápida (abren directo el formulario de nuevo movimiento)
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5"
            ):
                ui.label("Acciones rápidas").classes(
                    "text-base font-semibold text-slate-800"
                )
                with ui.row().classes("w-full gap-2.5 flex-wrap mt-2"):
                    ui.button(
                        "Registrar gasto",
                        icon="remove_circle_outline",
                        on_click=lambda: ui.navigate.to("/gastos?nuevo=1"),
                    ).props("unelevated no-caps color=negative").classes(
                        "text-white rounded-xl px-4 font-semibold"
                    )
                    ui.button(
                        "Registrar entrada",
                        icon="add_circle_outline",
                        on_click=lambda: ui.navigate.to("/entradas?nuevo=1"),
                    ).props("unelevated no-caps color=primary").classes(
                        "text-white rounded-xl px-4 font-semibold"
                    )
                    ui.button(
                        "Ver todos mis gastos",
                        icon="receipt_long",
                        on_click=lambda: ui.navigate.to("/gastos"),
                    ).props("outline no-caps").classes("text-slate-700 rounded-xl")

            # Últimos movimientos del mes
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between"):
                    ui.label("Movimientos recientes del mes").classes(
                        "text-base font-semibold text-slate-800"
                    )
                    recent_count_lbl = ui.label("").classes("text-xs text-slate-500")

                recent_container = ui.column().classes("w-full gap-2")

        def refresh_dashboard_ui() -> None:
            month_lbl.set_text(format_month_label(state["month_key"]))
            txs: list[Transaction] = state["transactions"]
            summary = summarize_month(txs)

            income_lbl.set_text(format_crc(summary.total_income))
            inc_word = "entrada" if summary.income_count == 1 else "entradas"
            income_sub_lbl.set_text(f"{summary.income_count} {inc_word}")

            expense_lbl.set_text(format_crc(summary.total_expense))
            exp_word = "gasto" if summary.expense_count == 1 else "gastos"
            expense_sub_lbl.set_text(f"{summary.expense_count} {exp_word}")

            balance_lbl.set_text(format_crc(summary.balance))
            if summary.balance > 0:
                balance_lbl.classes(
                    remove="text-slate-900 text-rose-700",
                    add="text-emerald-700",
                )
                balance_sub_lbl.set_text("Vas con saldo a favor")
            elif summary.balance < 0:
                balance_lbl.classes(
                    remove="text-slate-900 text-emerald-700",
                    add="text-rose-700",
                )
                balance_sub_lbl.set_text("Tus gastos superan tus entradas")
            else:
                balance_lbl.classes(
                    remove="text-emerald-700 text-rose-700",
                    add="text-slate-900",
                )
                balance_sub_lbl.set_text("Sin diferencia por ahora")

            recent_container.clear()
            with recent_container:
                if state["loading"]:
                    with ui.row().classes(
                        "w-full items-center justify-center py-6 gap-2 text-slate-500"
                    ):
                        ui.spinner(size="1.5rem", color="primary")
                        ui.label("Actualizando tu resumen...").classes("text-sm")
                    return

                if state["error"]:
                    ui.label(state["error"]).classes("text-sm text-rose-600")
                    return

                if not txs:
                    recent_count_lbl.set_text("")
                    with ui.row().classes(
                        "items-center gap-2.5 py-3 text-slate-500"
                    ):
                        ui.icon("receipt_long", size="sm")
                        ui.label(
                            f"Aún no tienes gastos ni entradas en {format_month_label(state['month_key'])}."
                        ).classes("text-sm")
                    return

                recent_slice = txs[:6]
                recent_count_lbl.set_text(
                    f"Mostrando {len(recent_slice)} de {len(txs)}"
                )
                for tx in recent_slice:
                    is_inc = tx.kind == "income"
                    bg_cls = "bg-emerald-50" if is_inc else "bg-rose-50"
                    ic_cls = "text-emerald-600" if is_inc else "text-rose-600"
                    amt_cls = "text-emerald-700" if is_inc else "text-rose-700"
                    sign = "+" if is_inc else "-"
                    title_txt = tx.description if tx.description else tx.category

                    with ui.row().classes(
                        "w-full items-center justify-between gap-3 py-2 "
                        "border-b border-slate-100 last:border-b-0 no-wrap"
                    ):
                        with ui.row().classes(
                            "items-center gap-3 min-w-0 flex-1 no-wrap"
                        ):
                            with ui.element("div").classes(
                                f"w-9 h-9 rounded-xl {bg_cls} flex items-center justify-center shrink-0"
                            ):
                                ui.icon(
                                    get_category_icon(tx.kind, tx.category),
                                    size="xs",
                                ).classes(ic_cls)
                            with ui.column().classes("gap-0 min-w-0 flex-1"):
                                ui.label(title_txt).classes(
                                    "text-sm font-semibold text-slate-800 truncate w-full"
                                )
                                sub_parts = [format_short_date(tx.tx_date)]
                                if tx.description:
                                    sub_parts.insert(0, tx.category)
                                sub_parts.append(tx.payment_method)
                                ui.label(" · ".join(sub_parts)).classes(
                                    "text-xs text-slate-500 truncate w-full"
                                )
                        ui.label(f"{sign}{format_crc(tx.amount)}").classes(
                            f"text-sm font-bold {amt_cls} shrink-0"
                        )

        async def load_summary() -> None:
            state["loading"] = True
            state["error"] = ""
            refresh_dashboard_ui()
            res = await list_month_transactions(user.uid, state["month_key"])
            state["loading"] = False
            if res.ok and res.data is not None:
                state["transactions"] = res.data
            else:
                state["transactions"] = []
                state["error"] = res.message
            refresh_dashboard_ui()

        refresh_dashboard_ui()
        ui.timer(0.05, load_summary, once=True)


def _kpi_card(
    title: str,
    value: str,
    subtitle: str,
    icon: str,
    value_color: str,
    icon_bg: str,
) -> tuple[ui.label, ui.label]:
    with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100 p-4"):
        with ui.row().classes("items-start justify-between w-full no-wrap"):
            with ui.column().classes("gap-0.5 min-w-0"):
                ui.label(title).classes(
                    "text-xs font-medium text-slate-500 uppercase tracking-wide"
                )
                val_lbl = ui.label(value).classes(f"text-2xl font-bold {value_color}")
                sub_lbl = ui.label(subtitle).classes("text-xs text-slate-500")
            with ui.element("div").classes(f"p-2.5 rounded-xl {icon_bg} shrink-0"):
                ui.icon(icon, size="sm").classes(value_color)
    return val_lbl, sub_lbl
