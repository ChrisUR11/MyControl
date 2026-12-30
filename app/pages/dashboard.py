"""Página principal (Inicio / Resumen financiero real por mes)."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.exchange_rate_service import (
    get_cached_usd_rate,
    get_hacienda_usd_rate,
)
from app.services.fixed_expense_service import (
    FixedExpenseMonthStatus,
    build_fixed_month_report,
    list_fixed_expenses,
)
from app.services.preferences_service import (
    UserPreferences,
    load_user_preferences,
    resolve_category_icon,
)
from app.services.transaction_service import (
    Transaction,
    list_month_transactions,
    summarize_month,
)
from app.ui.layout import app_layout
from app.ui.session import (
    get_cached_preferences,
    get_current_user,
    redirect_if_unauthenticated,
    save_cached_preferences,
)
from app.utils.dates import (
    current_month_key,
    format_month_label,
    format_short_date,
    shift_month_key,
)
from app.utils.export_csv import build_transactions_csv_bytes
from app.utils.formatting import format_crc, format_usd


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
            "fixed_items": [],
            "prefs": get_cached_preferences(),
            "usd_quote": get_cached_usd_rate(),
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
                    "items-center gap-1 mc-surface border border-slate-200 rounded-xl px-2 py-1 shadow-sm"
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

            # Botones de acción rápida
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
                        "Gastos fijos",
                        icon="event_repeat",
                        on_click=lambda: ui.navigate.to("/gastos-fijos"),
                    ).props("outline no-caps").classes("text-slate-700 rounded-xl")

            # Metas y presupuesto mensual (configurados en Personalización)
            goals_card = ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
            )
            with goals_card:
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("flag", size="xs", color="primary")
                        ui.label("Tus metas del mes").classes(
                            "text-base font-semibold text-slate-800"
                        )
                    ui.button(
                        "Personalizar",
                        on_click=lambda: ui.navigate.to("/personalizacion"),
                    ).props("flat dense no-caps").classes("text-xs text-emerald-700")
                goals_container = ui.column().classes("w-full gap-3")

            # Resumen de Gastos fijos del mes
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    with ui.row().classes("items-center gap-2"):
                        ui.icon("event_repeat", size="xs").classes("text-emerald-600")
                        ui.label("Compromisos fijos del mes").classes(
                            "text-base font-semibold text-slate-800"
                        )
                    ui.button(
                        "Administrar",
                        on_click=lambda: ui.navigate.to("/gastos-fijos"),
                    ).props("flat dense no-caps").classes("text-xs text-emerald-700")

                fixed_summary_container = ui.column().classes("w-full gap-2")

            def export_month_csv() -> None:
                txs: list[Transaction] = state["transactions"]
                if not txs:
                    ui.notify(
                        "Aún no hay movimientos en este mes para descargar.",
                        type="warning",
                        position="top",
                    )
                    return
                csv_bytes = build_transactions_csv_bytes(txs)
                ui.download(
                    csv_bytes,
                    f"mycontrol_resumen_{state['month_key']}.csv",
                )
                ui.notify(
                    "Descargando el reporte del mes para Excel...",
                    type="positive",
                    position="top",
                )

            # Últimos movimientos del mes
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between gap-2 flex-wrap"):
                    ui.label("Movimientos recientes del mes").classes(
                        "text-base font-semibold text-slate-800"
                    )
                    with ui.row().classes("items-center gap-2"):
                        recent_count_lbl = ui.label("").classes("text-xs text-slate-500")
                        ui.button(
                            "Exportar mes",
                            icon="download",
                            on_click=export_month_csv,
                        ).props("flat dense no-caps").classes(
                            "text-xs text-emerald-700"
                        )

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

            # Actualizar bloque de metas mensuales
            prefs: UserPreferences = state["prefs"]
            goals_container.clear()
            with goals_container:
                if prefs.monthly_budget <= 0 and prefs.monthly_savings_goal <= 0:
                    ui.label(
                        "Puedes definir un tope mensual de gastos o una meta de ahorro en la sección de Personalización."
                    ).classes("text-sm text-slate-500")
                else:
                    if prefs.monthly_budget > 0:
                        used_ratio = summary.total_expense / prefs.monthly_budget
                        pct_txt = f"{min(999.0, used_ratio * 100.0):.0f}%"
                        if used_ratio > 1.0:
                            bar_col = "negative"
                            b_note = f"Superaste tu tope por {format_crc(summary.total_expense - prefs.monthly_budget)}"
                        elif used_ratio >= 0.8:
                            bar_col = "warning"
                            b_note = f"Te quedan {format_crc(prefs.monthly_budget - summary.total_expense)} dentro de tu tope"
                        else:
                            bar_col = "positive"
                            b_note = f"Te quedan {format_crc(prefs.monthly_budget - summary.total_expense)} disponibles en tu tope"

                        with ui.column().classes("w-full gap-1"):
                            with ui.row().classes(
                                "w-full items-center justify-between text-sm"
                            ):
                                ui.label("Tope mensual de gastos").classes(
                                    "font-semibold text-slate-800"
                                )
                                ui.label(
                                    f"{format_crc(summary.total_expense)} de {format_crc(prefs.monthly_budget)} ({pct_txt})"
                                ).classes("font-bold text-slate-700")
                            ui.linear_progress(
                                value=min(1.0, max(0.0, used_ratio)),
                                show_value=False,
                            ).props(
                                f"rounded size=8px color={bar_col} track-color=grey-3"
                            )
                            ui.label(b_note).classes("text-xs text-slate-500")

                    if prefs.monthly_savings_goal > 0:
                        current_saved = max(0.0, summary.balance)
                        goal_ratio = current_saved / prefs.monthly_savings_goal
                        goal_pct = f"{min(999.0, goal_ratio * 100.0):.0f}%"
                        if summary.balance >= prefs.monthly_savings_goal:
                            g_note = "¡Excelente! Tu disponible actual cubre tu meta de ahorro del mes."
                        else:
                            faltante = prefs.monthly_savings_goal - max(
                                0.0, summary.balance
                            )
                            g_note = f"Te faltan {format_crc(faltante)} disponibles para alcanzar tu meta."

                        with ui.column().classes("w-full gap-1"):
                            with ui.row().classes(
                                "w-full items-center justify-between text-sm"
                            ):
                                ui.label("Meta mensual de ahorro").classes(
                                    "font-semibold text-slate-800"
                                )
                                ui.label(
                                    f"{format_crc(current_saved)} de {format_crc(prefs.monthly_savings_goal)} ({goal_pct})"
                                ).classes("font-bold text-slate-700")
                            ui.linear_progress(
                                value=min(1.0, max(0.0, goal_ratio)),
                                show_value=False,
                            ).props(
                                "rounded size=8px color=primary track-color=grey-3"
                            )
                            ui.label(g_note).classes("text-xs text-slate-500")

            # Actualizar bloque de gastos fijos
            q_obj = state["usd_quote"]
            fixed_statuses, fixed_overview = build_fixed_month_report(
                state["fixed_items"],
                txs,
                state["month_key"],
                usd_sell_rate=q_obj.sell if q_obj else None,
            )
            fixed_summary_container.clear()
            with fixed_summary_container:
                if state["loading"]:
                    ui.label("Revisando tus pagos fijos...").classes(
                        "text-xs text-slate-500"
                    )
                elif fixed_overview.active_count == 0:
                    ui.label(
                        "Aún no has configurado gastos fijos (como alquiler, luz o internet)."
                    ).classes("text-sm text-slate-500")
                elif fixed_overview.pending_count == 0:
                    with ui.row().classes(
                        "items-center gap-2 text-emerald-700 bg-emerald-50 rounded-xl px-3 py-2 w-full"
                    ):
                        ui.icon("check_circle", size="xs")
                        ui.label(
                            f"¡Tus {fixed_overview.active_count} gastos fijos de este mes están al día!"
                        ).classes("text-sm font-medium")
                else:
                    pend_items: list[FixedExpenseMonthStatus] = [
                        s
                        for s in fixed_statuses
                        if s.status not in ("paid", "paused")
                    ]
                    pend_w = (
                        "pago pendiente"
                        if fixed_overview.pending_count == 1
                        else "pagos pendientes"
                    )
                    ui.label(
                        f"Te quedan {fixed_overview.pending_count} {pend_w} por {format_crc(fixed_overview.total_pending)}:"
                    ).classes("text-xs font-medium text-slate-600")
                    for st in pend_items[:3]:
                        badge_cls = (
                            "text-rose-700 bg-rose-50"
                            if st.status == "overdue"
                            else "text-amber-800 bg-amber-50"
                        )
                        with ui.row().classes(
                            "w-full items-center justify-between gap-2 py-1.5 border-b border-slate-100 last:border-b-0 no-wrap"
                        ):
                            with ui.row().classes(
                                "items-center gap-2 min-w-0 flex-1 no-wrap"
                            ):
                                ui.label(st.item.name).classes(
                                    "text-sm font-semibold text-slate-800 truncate"
                                )
                                ui.label(st.status_label).classes(
                                    f"text-[11px] font-medium px-2 py-0.5 rounded-full shrink-0 {badge_cls}"
                                )
                            ui.label(format_crc(st.effective_crc_amount)).classes(
                                "text-sm font-bold text-slate-800 shrink-0"
                            )

            # Actualizar lista de movimientos recientes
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
                                    resolve_category_icon(
                                        tx.kind, tx.category, state["prefs"]
                                    ),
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
                                if tx.original_currency == "USD" and tx.original_amount > 0:
                                    sub_parts.append(
                                        f"{format_usd(tx.original_amount)} USD (TC ₡{tx.exchange_rate:,.2f})"
                                    )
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
            tx_res, fixed_res, prefs_res, quote_res = await asyncio.gather(
                list_month_transactions(user.uid, state["month_key"]),
                list_fixed_expenses(user.uid),
                load_user_preferences(user.uid),
                get_hacienda_usd_rate(),
            )
            if quote_res is not None:
                state["usd_quote"] = quote_res
            state["loading"] = False
            if tx_res.ok and tx_res.data is not None:
                state["transactions"] = tx_res.data
            else:
                state["transactions"] = []
                state["error"] = tx_res.message

            if fixed_res.ok and fixed_res.data is not None:
                state["fixed_items"] = fixed_res.data

            if prefs_res.ok and prefs_res.data is not None:
                state["prefs"] = prefs_res.data
                save_cached_preferences(prefs_res.data)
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
