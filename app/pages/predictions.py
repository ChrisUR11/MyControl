"""Página de Predicciones ('/predicciones') con pronóstico inteligente y simulador."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.analytics_service import (
    PredictionReport,
    build_prediction_report,
)
from app.services.exchange_rate_service import get_hacienda_usd_rate
from app.services.fixed_expense_service import list_fixed_expenses
from app.services.transaction_service import list_multi_month_transactions
from app.ui.layout import app_layout
from app.ui.session import (
    get_cached_preferences,
    get_current_user,
    redirect_if_unauthenticated,
)
from app.utils.dates import (
    current_month_key,
    format_month_label,
    recent_month_keys,
)
from app.utils.formatting import format_crc


def register_predictions_page() -> None:
    """Registra la ruta protegida '/predicciones'."""

    @ui.page("/predicciones")
    def predictions_page() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None
        uid = user.uid

        state: dict[str, Any] = {
            "loading": True,
            "error": "",
            "report": None,
        }

        with app_layout("Predicciones", "/predicciones"):
            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label("Pronóstico de tus finanzas").classes(
                        "text-2xl font-bold text-slate-900"
                    )
                    ui.label(
                        "Estimamos cómo cerrarás el mes combinando tu ritmo de gasto diario con tus pagos fijos pendientes."
                    ).classes("text-sm text-slate-500")

                ui.button(
                    "Ver tendencias",
                    icon="bar_chart",
                    on_click=lambda: ui.navigate.to("/tendencias"),
                ).props("outline dense no-caps").classes(
                    "text-slate-700 rounded-xl px-3 py-1.5 text-xs sm:text-sm"
                )

            body_container = ui.column().classes("w-full gap-4")

        def render_body() -> None:
            body_container.clear()
            with body_container:
                if state["loading"]:
                    with ui.card().classes(
                        "w-full rounded-2xl border border-slate-100 p-10 items-center gap-2"
                    ):
                        ui.spinner(size="2.2rem", color="primary")
                        ui.label("Calculando tu pronóstico...").classes(
                            "text-sm text-slate-500"
                        )
                    return

                if state["error"]:
                    with ui.card().classes(
                        "w-full rounded-2xl border border-rose-200 bg-rose-50 p-5 gap-2"
                    ):
                        ui.label(state["error"]).classes("text-sm text-rose-700")
                        ui.button(
                            "Intentar de nuevo",
                            icon="refresh",
                            on_click=load_predictions,
                        ).props("flat dense no-caps").classes("text-rose-700 w-fit")
                    return

                report: Optional[PredictionReport] = state["report"]
                if report is not None:
                    _draw_prediction_view(
                        report,
                        is_dark=get_cached_preferences().dark_mode,
                    )

        async def load_predictions() -> None:
            state["loading"] = True
            state["error"] = ""
            render_body()

            cur_mk = current_month_key()
            months_to_fetch = recent_month_keys(cur_mk, count=4)

            tx_res, fixed_res, quote_res = await asyncio.gather(
                list_multi_month_transactions(uid, months_to_fetch),
                list_fixed_expenses(uid),
                get_hacienda_usd_rate(),
            )
            state["loading"] = False
            if not tx_res.ok:
                state["error"] = tx_res.message
            elif not fixed_res.ok:
                state["error"] = fixed_res.message
            else:
                state["report"] = build_prediction_report(
                    tx_res.data or {},
                    fixed_res.data or [],
                    usd_sell_rate=quote_res.sell if quote_res else None,
                )
            render_body()

        render_body()
        ui.timer(0.05, load_predictions, once=True)


def _draw_prediction_view(
    report: PredictionReport,
    *,
    is_dark: bool = False,
) -> None:
    axis_text = "#cbd5e1" if is_dark else "#475569"
    grid_line = "#1f2937" if is_dark else "#e2e8f0"
    tooltip_style = (
        {
            "backgroundColor": "#1e293b",
            "borderColor": "#334155",
            "textStyle": {"color": "#f8fafc"},
        }
        if is_dark
        else {}
    )
    tone_styles = {
        "positive": (
            "bg-emerald-50 border-emerald-200 text-emerald-900",
            "verified",
            "text-emerald-600",
        ),
        "warning": (
            "bg-amber-50 border-amber-200 text-amber-900",
            "tips_and_updates",
            "text-amber-600",
        ),
        "negative": (
            "bg-rose-50 border-rose-200 text-rose-900",
            "warning_amber",
            "text-rose-600",
        ),
    }
    banner_cls, banner_icon, icon_cls = tone_styles.get(
        report.status_tone, tone_styles["warning"]
    )

    # --- 1. Banner de diagnóstico claro ---
    with ui.card().classes(
        f"w-full rounded-2xl shadow-none border p-4 sm:p-5 {banner_cls}"
    ):
        with ui.row().classes("w-full items-start gap-3 no-wrap"):
            ui.icon(banner_icon, size="md").classes(f"{icon_cls} shrink-0 mt-0.5")
            with ui.column().classes("gap-1 flex-1"):
                ui.label(report.headline).classes("text-base font-bold leading-snug")
                rem_w = (
                    "día restante"
                    if report.days_remaining == 1
                    else "días restantes"
                )
                ui.label(
                    f"{format_month_label(report.month_key)} · Día {report.days_elapsed} de {report.days_in_month} ({report.days_remaining} {rem_w})"
                ).classes("text-xs opacity-80 font-medium")

    # --- 2. 4 tarjetas KPI del pronóstico ---
    end_color = (
        "text-emerald-700"
        if report.projected_end_balance >= 0
        else "text-rose-700"
    )
    end_bg = (
        "bg-emerald-50" if report.projected_end_balance >= 0 else "bg-rose-50"
    )

    with ui.element("div").classes(
        "w-full grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
    ):
        _forecast_kpi(
            "Saldo estimado a fin de mes",
            format_crc(report.projected_end_balance),
            "Lo que te quedaría libre",
            "savings",
            end_color,
            end_bg,
        )
        _forecast_kpi(
            "Gasto total estimado",
            format_crc(report.projected_total_expense),
            f"Hoy llevas {format_crc(report.spent_so_far)}",
            "trending_down",
            "text-rose-700",
            "bg-rose-50",
        )
        _forecast_kpi(
            "Entradas estimadas",
            format_crc(report.projected_income),
            "Promedio reciente"
            if report.using_historical_income
            else "Según tus entradas del mes",
            "trending_up",
            "text-emerald-700",
            "bg-emerald-50",
        )
        _forecast_kpi(
            "Tope diario sugerido",
            format_crc(report.safe_daily_allowance),
            "Para gastos diarios no fijos",
            "today",
            "text-slate-900",
            "bg-slate-100",
        )

    # --- 3. Desglose paso a paso del cálculo + recomendaciones ---
    with ui.element("div").classes(
        "w-full grid grid-cols-1 lg:grid-cols-12 gap-4"
    ):
        with ui.card().classes(
            "lg:col-span-7 w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
        ):
            ui.label("¿De dónde sale tu gasto estimado del mes?").classes(
                "text-base font-bold text-slate-900"
            )
            ui.label(
                "Separamos tus pagos fijos de tus compras diarias para darte un número realista."
            ).classes("text-xs text-slate-500")

            _breakdown_row(
                "Pagos fijos ya cubiertos este mes",
                report.fixed_paid_so_far,
                "check_circle",
                "text-emerald-600",
            )
            _breakdown_row(
                "Gastos diarios que ya hiciste",
                report.variable_spent_so_far,
                "shopping_bag",
                "text-rose-600",
            )
            _breakdown_row(
                f"Pagos fijos que aún faltan ({report.pending_fixed_count})",
                report.pending_fixed_amount,
                "event_repeat",
                "text-amber-600",
            )
            _breakdown_row(
                f"Gastos diarios estimados ({report.days_remaining} días × {format_crc(report.daily_variable_pace)}/día)",
                report.projected_remaining_variable,
                "auto_graph",
                "text-sky-600",
            )

            ui.separator().classes("my-1")
            with ui.row().classes("w-full items-center justify-between"):
                ui.label("Total estimado al cerrar el mes").classes(
                    "text-sm font-bold text-slate-900"
                )
                ui.label(format_crc(report.projected_total_expense)).classes(
                    "text-base font-bold text-rose-700"
                )

        # Consejos claros + Simulador interactivo de ahorro
        with ui.card().classes(
            "lg:col-span-5 w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
        ):
            with ui.row().classes("items-center gap-2"):
                ui.icon("tune", size="xs").classes("text-emerald-600")
                ui.label("Simulador rápido de ahorro").classes(
                    "text-base font-bold text-slate-900"
                )
            ui.label(
                "Mueve la barra para ver cuánto ahorrarías si bajas un poco tus gastos diarios (antojos, salidas, compras no fijas):"
            ).classes("text-xs text-slate-500")

            cut_pct_lbl = ui.label("Reducción simulada: 15%").classes(
                "text-sm font-semibold text-emerald-800 mt-1"
            )
            slider = ui.slider(min=0, max=50, step=5, value=15).props(
                "color=primary"
            )
            sim_result_box = ui.column().classes(
                "w-full rounded-xl bg-emerald-50 border border-emerald-200 p-3 gap-1"
            )
            with sim_result_box:
                sim_month_lbl = ui.label("").classes(
                    "text-sm font-bold text-emerald-900"
                )
                sim_3m_lbl = ui.label("").classes(
                    "text-xs text-emerald-800"
                )

            base_future_monthly_var = (
                report.next_months[0].estimated_variable
                if report.next_months
                else report.daily_variable_pace * 30.0
            )

            def update_simulator() -> None:
                pct = float(slider.value or 0)
                cut_pct_lbl.set_text(f"Reducción simulada: {pct:.0f}%")
                extra_this_month = report.projected_remaining_variable * (pct / 100.0)
                extra_three_months = (base_future_monthly_var * 3.0) * (pct / 100.0)
                new_end_balance = report.projected_end_balance + extra_this_month
                sim_month_lbl.set_text(
                    f"Este mes cerrarías en {format_crc(new_end_balance)} (+{format_crc(extra_this_month)})"
                )
                sim_3m_lbl.set_text(
                    f"En los próximos 3 meses sumarías {format_crc(extra_three_months)} adicionales."
                )

            slider.on_value_change(lambda _: update_simulator())
            update_simulator()

            if report.tips:
                ui.separator().classes("my-1")
                ui.label("Recomendaciones para ti").classes(
                    "text-xs font-bold uppercase tracking-wide text-slate-500"
                )
                for tip in report.tips:
                    with ui.row().classes("items-start gap-2 no-wrap"):
                        ui.icon("lightbulb", size="xs").classes(
                            "text-amber-500 shrink-0 mt-0.5"
                        )
                        ui.label(tip).classes("text-xs text-slate-600 leading-relaxed")

    # --- 4. Proyección de los próximos 3 meses ---
    if report.next_months:
        with ui.card().classes(
            "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
        ):
            total_3m_savings = sum(m.expected_savings for m in report.next_months)
            with ui.row().classes(
                "w-full items-center justify-between gap-2 flex-wrap"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label("Panorama para los próximos 3 meses").classes(
                        "text-base font-bold text-slate-900"
                    )
                    ui.label(
                        "Basado en tus compromisos fijos activos y tu promedio de entradas y gastos diarios."
                    ).classes("text-xs text-slate-500")

                badge_col = "positive" if total_3m_savings >= 0 else "negative"
                lbl_3m = (
                    f"Ahorro potencial en 3 meses: {format_crc(total_3m_savings)}"
                    if total_3m_savings >= 0
                    else f"Faltante proyectado en 3 meses: {format_crc(abs(total_3m_savings))}"
                )
                ui.badge(lbl_3m, color=badge_col).classes(
                    "text-xs font-semibold px-2.5 py-1"
                )

            ui.echart(
                {
                    "tooltip": {"trigger": "axis", **tooltip_style},
                    "legend": {
                        "data": [
                            "Entradas esperadas (₡)",
                            "Gastos fijos (₡)",
                            "Gastos diarios est. (₡)",
                        ],
                        "bottom": 0,
                        "textStyle": {"color": axis_text},
                    },
                    "grid": {
                        "left": "3%",
                        "right": "3%",
                        "top": "10%",
                        "bottom": "16%",
                        "containLabel": True,
                    },
                    "xAxis": {
                        "type": "category",
                        "data": [m.full_label for m in report.next_months],
                        "axisLabel": {"color": axis_text},
                    },
                    "yAxis": {
                        "type": "value",
                        "axisLabel": {"color": axis_text},
                        "splitLine": {"lineStyle": {"color": grid_line}},
                    },
                    "series": [
                        {
                            "name": "Entradas esperadas (₡)",
                            "type": "bar",
                            "barMaxWidth": 30,
                            "itemStyle": {
                                "color": "#059669",
                                "borderRadius": [6, 6, 0, 0],
                            },
                            "data": [
                                round(m.expected_income, 0)
                                for m in report.next_months
                            ],
                        },
                        {
                            "name": "Gastos fijos (₡)",
                            "type": "bar",
                            "stack": "gasto",
                            "barMaxWidth": 30,
                            "itemStyle": {"color": "#f59e0b"},
                            "data": [
                                round(m.fixed_commitment, 0)
                                for m in report.next_months
                            ],
                        },
                        {
                            "name": "Gastos diarios est. (₡)",
                            "type": "bar",
                            "stack": "gasto",
                            "barMaxWidth": 30,
                            "itemStyle": {
                                "color": "#f43f5e",
                                "borderRadius": [6, 6, 0, 0],
                            },
                            "data": [
                                round(m.estimated_variable, 0)
                                for m in report.next_months
                            ],
                        },
                    ],
                }
            ).classes("w-full h-64")


def _forecast_kpi(
    title: str,
    value: str,
    subtitle: str,
    icon: str,
    color_cls: str,
    bg_cls: str,
) -> None:
    with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100 p-4"):
        with ui.row().classes("items-start justify-between w-full no-wrap"):
            with ui.column().classes("gap-0.5 min-w-0"):
                ui.label(title).classes(
                    "text-xs font-medium text-slate-500 uppercase tracking-wide"
                )
                ui.label(value).classes(f"text-xl sm:text-2xl font-bold {color_cls}")
                ui.label(subtitle).classes("text-xs text-slate-500")
            with ui.element("div").classes(f"p-2.5 rounded-xl {bg_cls} shrink-0"):
                ui.icon(icon, size="sm").classes(color_cls)


def _breakdown_row(
    label: str,
    amount: float,
    icon: str,
    icon_cls: str,
) -> None:
    with ui.row().classes(
        "w-full items-center justify-between gap-2 py-1.5 no-wrap"
    ):
        with ui.row().classes("items-center gap-2.5 min-w-0 flex-1 no-wrap"):
            ui.icon(icon, size="xs").classes(f"{icon_cls} shrink-0")
            ui.label(label).classes("text-sm text-slate-700 truncate")
        ui.label(format_crc(amount)).classes(
            "text-sm font-semibold text-slate-900 shrink-0"
        )
