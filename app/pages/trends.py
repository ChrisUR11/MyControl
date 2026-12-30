"""Página de Tendencias ('/tendencias') con gráficos interactivos en colones (₡)."""

from __future__ import annotations

from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.analytics_service import TrendsReport, build_trends_report
from app.services.preferences_service import resolve_category_icon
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
    shift_month_key,
)
from app.utils.formatting import format_crc

_CHART_PALETTE = [
    "#059669",
    "#0ea5e9",
    "#f59e0b",
    "#8b5cf6",
    "#ec4899",
    "#14b8a6",
    "#f97316",
    "#6366f1",
    "#64748b",
]


def register_trends_page() -> None:
    """Registra la ruta protegida '/tendencias'."""

    @ui.page("/tendencias")
    def trends_page() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None
        uid = user.uid

        state: dict[str, Any] = {
            "month_key": current_month_key(),
            "months_range": 6,
            "loading": True,
            "error": "",
            "grouped_txs": {},
        }

        with app_layout("Tendencias", "/tendencias"):
            # Encabezado + controles de periodo
            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label("Tendencias de tus finanzas").classes(
                        "text-2xl font-bold text-slate-900"
                    )
                    ui.label(
                        "Descubre cómo evolucionan tus entradas y en qué se concentran tus gastos."
                    ).classes("text-sm text-slate-500")

                with ui.row().classes("items-center gap-2 flex-wrap"):
                    ui.button(
                        "Predicciones",
                        icon="auto_graph",
                        on_click=lambda: ui.navigate.to("/predicciones"),
                    ).props("outline dense no-caps").classes(
                        "text-slate-700 rounded-xl px-3 py-1.5 text-xs sm:text-sm"
                    )

                    range_select = (
                        ui.select(
                            options={6: "Últimos 6 meses", 12: "Últimos 12 meses"},
                            value=6,
                        )
                        .props("outlined dense")
                        .classes("mc-surface rounded-xl min-w-[155px]")
                    )

                    with ui.row().classes(
                        "items-center gap-1 mc-surface border border-slate-200 rounded-xl px-2 py-1 shadow-sm"
                    ):
                        async def go_prev() -> None:
                            state["month_key"] = shift_month_key(
                                state["month_key"], -1
                            )
                            await reload_trends()

                        async def go_next() -> None:
                            state["month_key"] = shift_month_key(
                                state["month_key"], 1
                            )
                            await reload_trends()

                        ui.button(icon="chevron_left", on_click=go_prev).props(
                            "flat round dense size=sm"
                        ).classes("text-slate-600")
                        month_lbl = ui.label(
                            format_month_label(state["month_key"])
                        ).classes(
                            "text-sm font-semibold text-slate-800 min-w-[132px] text-center"
                        )
                        ui.button(icon="chevron_right", on_click=go_next).props(
                            "flat round dense size=sm"
                        ).classes("text-slate-600")

            content_box = ui.column().classes("w-full gap-4")

        async def on_range_change(e: Any) -> None:
            state["months_range"] = int(e.value or 6)
            await reload_trends()

        range_select.on_value_change(on_range_change)

        def render_content() -> None:
            month_lbl.set_text(format_month_label(state["month_key"]))
            content_box.clear()

            with content_box:
                if state["loading"]:
                    with ui.card().classes(
                        "w-full rounded-2xl border border-slate-100 p-10 items-center gap-2"
                    ):
                        ui.spinner(size="2.2rem", color="primary")
                        ui.label("Preparando tus gráficos...").classes(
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
                            on_click=reload_trends,
                        ).props("flat dense no-caps").classes("text-rose-700 w-fit")
                    return

                ordered_keys = recent_month_keys(
                    state["month_key"], count=state["months_range"]
                )
                report = build_trends_report(
                    state["grouped_txs"],
                    ordered_keys,
                    state["month_key"],
                )
                _draw_trends_report(
                    report,
                    is_dark=get_cached_preferences().dark_mode,
                )

        async def reload_trends() -> None:
            state["loading"] = True
            state["error"] = ""
            render_content()

            # Pedimos 1 mes extra hacia atrás para poder comparar contra el mes previo
            ordered_keys = recent_month_keys(
                state["month_key"], count=state["months_range"] + 1
            )
            res = await list_multi_month_transactions(uid, ordered_keys)
            state["loading"] = False
            if res.ok and res.data is not None:
                state["grouped_txs"] = res.data
            else:
                state["grouped_txs"] = {}
                state["error"] = res.message
            render_content()

        render_content()
        ui.timer(0.05, reload_trends, once=True)


def _draw_trends_report(report: TrendsReport, *, is_dark: bool = False) -> None:
    axis_text = "#cbd5e1" if is_dark else "#475569"
    grid_line = "#1f2937" if is_dark else "#e2e8f0"
    pie_border = "#111827" if is_dark else "#ffffff"
    tooltip_style = (
        {
            "backgroundColor": "#1e293b",
            "borderColor": "#334155",
            "textStyle": {"color": "#f8fafc"},
        }
        if is_dark
        else {}
    )
    # --- 1. Tarjetas de hallazgos rápidos ---
    with ui.element("div").classes(
        "w-full grid grid-cols-1 md:grid-cols-3 gap-4"
    ):
        # Capacidad de ahorro
        if report.savings_rate_pct is None:
            rate_val = "Sin entradas"
            rate_sub = "Registra entradas este mes para medir tu ahorro"
            rate_cls = "text-slate-700"
        elif report.savings_rate_pct >= 0:
            rate_val = f"{report.savings_rate_pct:.0f}%"
            rate_sub = f"Te quedan libres {format_crc(report.current_balance)}"
            rate_cls = "text-emerald-700"
        else:
            rate_val = f"{report.savings_rate_pct:.0f}%"
            rate_sub = f"Sobregiro de {format_crc(abs(report.current_balance))}"
            rate_cls = "text-rose-700"

        with ui.card().classes(
            "w-full rounded-2xl shadow-sm border border-slate-100 p-4 gap-1"
        ):
            ui.label("Porcentaje disponible del mes").classes(
                "text-xs font-medium uppercase tracking-wide text-slate-500"
            )
            ui.label(rate_val).classes(f"text-2xl font-bold {rate_cls}")
            ui.label(rate_sub).classes("text-xs text-slate-500")

        # Comparación vs mes pasado
        with ui.card().classes(
            "w-full rounded-2xl shadow-sm border border-slate-100 p-4 gap-1"
        ):
            with ui.row().classes("items-center gap-1.5"):
                ui.icon("compare_arrows", size="xs").classes("text-emerald-600")
                ui.label("Frente al mes anterior").classes(
                    "text-xs font-medium uppercase tracking-wide text-slate-500"
                )
            ui.label(report.vs_prev_message).classes(
                "text-sm font-semibold text-slate-800 mt-1 leading-snug"
            )

        # Mayor categoría
        with ui.card().classes(
            "w-full rounded-2xl shadow-sm border border-slate-100 p-4 gap-1"
        ):
            with ui.row().classes("items-center gap-1.5"):
                ui.icon("pie_chart", size="xs").classes("text-amber-600")
                ui.label("Principal destino").classes(
                    "text-xs font-medium uppercase tracking-wide text-slate-500"
                )
            ui.label(report.top_category_message).classes(
                "text-sm font-semibold text-slate-800 mt-1 leading-snug"
            )

    # --- 2. Gráfico histórico: Entradas vs Gastos mes a mes ---
    with ui.card().classes(
        "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-2"
    ):
        ui.label("Evolución mensual: Entradas vs Gastos").classes(
            "text-base font-bold text-slate-900"
        )
        ui.label(
            "Compara cuánto dinero entró y cuánto salió en cada uno de los últimos meses."
        ).classes("text-xs text-slate-500")

        x_labels = [p.short_label for p in report.history]
        incomes = [p.income for p in report.history]
        expenses = [p.expense for p in report.history]

        ui.echart(
            {
                "tooltip": {"trigger": "axis", **tooltip_style},
                "legend": {
                    "data": ["Entradas (₡)", "Gastos (₡)"],
                    "bottom": 0,
                    "textStyle": {"color": axis_text},
                },
                "grid": {
                    "left": "3%",
                    "right": "3%",
                    "top": "10%",
                    "bottom": "15%",
                    "containLabel": True,
                },
                "xAxis": {
                    "type": "category",
                    "data": x_labels,
                    "axisTick": {"alignWithLabel": True},
                    "axisLabel": {"color": axis_text},
                },
                "yAxis": {
                    "type": "value",
                    "axisLabel": {"color": axis_text},
                    "splitLine": {"lineStyle": {"color": grid_line}},
                },
                "series": [
                    {
                        "name": "Entradas (₡)",
                        "type": "bar",
                        "barMaxWidth": 28,
                        "itemStyle": {
                            "color": "#059669",
                            "borderRadius": [6, 6, 0, 0],
                        },
                        "data": incomes,
                    },
                    {
                        "name": "Gastos (₡)",
                        "type": "bar",
                        "barMaxWidth": 28,
                        "itemStyle": {
                            "color": "#e11d48",
                            "borderRadius": [6, 6, 0, 0],
                        },
                        "data": expenses,
                    },
                ],
            }
        ).classes("w-full h-72")

    # --- 3. Distribución por categoría del mes seleccionado ---
    with ui.card().classes(
        "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
    ):
        ui.label(
            f"¿En qué gastaste en {format_month_label(report.selected_month)}?"
        ).classes("text-base font-bold text-slate-900")

        if not report.expense_by_category:
            with ui.row().classes("items-center gap-2 py-4 text-slate-500"):
                ui.icon("donut_large", size="sm")
                ui.label(
                    "Aún no hay gastos registrados en este mes para mostrar la distribución por categorías."
                ).classes("text-sm")
        else:
            with ui.element("div").classes(
                "w-full grid grid-cols-1 md:grid-cols-12 gap-5 items-center"
            ):
                pie_data = [
                    {"name": c.category, "value": c.amount}
                    for c in report.expense_by_category
                ]
                with ui.column().classes("md:col-span-5 w-full"):
                    ui.echart(
                        {
                            "color": _CHART_PALETTE,
                            "tooltip": {"trigger": "item", **tooltip_style},
                            "series": [
                                {
                                    "name": "Gastos (₡)",
                                    "type": "pie",
                                    "radius": ["45%", "75%"],
                                    "itemStyle": {
                                        "borderRadius": 6,
                                        "borderColor": pie_border,
                                        "borderWidth": 2,
                                    },
                                    "label": {"show": False},
                                    "data": pie_data,
                                }
                            ],
                        }
                    ).classes("w-full h-60")

                with ui.column().classes("md:col-span-7 w-full gap-2.5"):
                    for idx, cat in enumerate(report.expense_by_category):
                        dot_color = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
                        with ui.column().classes("w-full gap-1"):
                            with ui.row().classes(
                                "w-full items-center justify-between gap-2 no-wrap"
                            ):
                                with ui.row().classes(
                                    "items-center gap-2 min-w-0 no-wrap"
                                ):
                                    ui.element("div").classes(
                                        "w-2.5 h-2.5 rounded-full shrink-0"
                                    ).style(f"background-color: {dot_color}")
                                    ui.icon(
                                        resolve_category_icon(
                                            "expense",
                                            cat.category,
                                            get_cached_preferences(),
                                        ),
                                        size="xs",
                                    ).classes("text-slate-500 shrink-0")
                                    ui.label(cat.category).classes(
                                        "text-sm font-semibold text-slate-800 truncate"
                                    )
                                ui.label(
                                    f"{format_crc(cat.amount)} ({cat.share_pct:.0f}%)"
                                ).classes(
                                    "text-sm font-bold text-slate-800 shrink-0"
                                )
                            with ui.element("div").classes(
                                "w-full h-2 bg-slate-100 rounded-full overflow-hidden"
                            ):
                                ui.element("div").classes(
                                    "h-full rounded-full"
                                ).style(
                                    f"width: {max(3.0, cat.share_pct)}%; background-color: {dot_color}"
                                )

    # --- 4. Ritmo diario del mes + Medios de pago ---
    with ui.element("div").classes(
        "w-full grid grid-cols-1 lg:grid-cols-12 gap-4"
    ):
        # Gastos día a día
        with ui.card().classes(
            "lg:col-span-7 w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-2"
        ):
            ui.label("Gastos día por día del mes").classes(
                "text-base font-bold text-slate-900"
            )
            ui.label(
                "Identifica fácilmente qué días del mes tuviste mayores salidas de dinero."
            ).classes("text-xs text-slate-500")

            ui.echart(
                {
                    "tooltip": {"trigger": "axis", **tooltip_style},
                    "grid": {
                        "left": "3%",
                        "right": "3%",
                        "top": "10%",
                        "bottom": "10%",
                        "containLabel": True,
                    },
                    "xAxis": {
                        "type": "category",
                        "data": report.daily_days,
                        "axisLabel": {"color": axis_text},
                    },
                    "yAxis": {
                        "type": "value",
                        "axisLabel": {"color": axis_text},
                        "splitLine": {"lineStyle": {"color": grid_line}},
                    },
                    "series": [
                        {
                            "name": "Gastado ese día (₡)",
                            "type": "bar",
                            "itemStyle": {
                                "color": "#f43f5e",
                                "borderRadius": [4, 4, 0, 0],
                            },
                            "data": report.daily_expenses,
                        }
                    ],
                }
            ).classes("w-full h-56")

        # Medios de pago utilizados
        with ui.card().classes(
            "lg:col-span-5 w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
        ):
            ui.label("Medios de pago más usados").classes(
                "text-base font-bold text-slate-900"
            )
            ui.label(
                "Cómo pagaste tus gastos durante este mes."
            ).classes("text-xs text-slate-500")

            if not report.expense_by_method:
                ui.label("Sin pagos registrados en este mes.").classes(
                    "text-sm text-slate-500 py-4"
                )
            else:
                for m in report.expense_by_method:
                    mov_w = "pago" if m.count == 1 else "pagos"
                    with ui.column().classes("w-full gap-1"):
                        with ui.row().classes(
                            "w-full items-center justify-between text-sm"
                        ):
                            ui.label(f"{m.category} ({m.count} {mov_w})").classes(
                                "font-semibold text-slate-800"
                            )
                            ui.label(
                                f"{format_crc(m.amount)} · {m.share_pct:.0f}%"
                            ).classes("font-bold text-slate-700")
                        ui.linear_progress(
                            value=m.share_pct / 100.0, show_value=False
                        ).props("rounded size=7px color=primary track-color=grey-3")
