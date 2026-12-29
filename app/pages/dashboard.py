"""Página principal (Inicio / Resumen)."""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.ui.layout import app_layout
from app.ui.session import get_current_user, redirect_if_unauthenticated
from app.utils.formatting import format_crc


def register_dashboard_page() -> None:
    """Registra la ruta '/' del panel principal (protegida con sesión)."""

    @ui.page("/")
    def index() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        greeting_name = user.name if user else ""

        with app_layout("Inicio", "/"):
            with ui.column().classes("gap-1"):
                ui.label(
                    f"¡Hola, {greeting_name}!" if greeting_name else "Resumen general"
                ).classes("text-2xl font-bold text-slate-900")
                ui.label(
                    "Aquí tienes el panorama de tus finanzas de este mes."
                ).classes("text-sm text-slate-500")

            # Tarjetas KPI responsivas (1 col en cel, 3 col en compu)
            with ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-3 gap-4"
            ):
                _kpi_card(
                    "Disponible del mes",
                    format_crc(0),
                    "account_balance",
                    "text-slate-900",
                    "bg-slate-100",
                )
                _kpi_card(
                    "Entradas",
                    format_crc(0),
                    "trending_up",
                    "text-emerald-700",
                    "bg-emerald-50",
                )
                _kpi_card(
                    "Gastos",
                    format_crc(0),
                    "trending_down",
                    "text-rose-700",
                    "bg-rose-50",
                )

            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-5"
            ):
                ui.label("Movimientos recientes").classes(
                    "text-base font-semibold text-slate-800"
                )
                with ui.row().classes("items-center gap-2 mt-2 text-slate-500"):
                    ui.icon("receipt_long", size="sm")
                    ui.label(
                        "Aún no tienes gastos ni entradas registrados este mes."
                    ).classes("text-sm")

            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-5"
            ):
                ui.label("Accesos rápidos").classes(
                    "text-base font-semibold text-slate-800"
                )
                with ui.row().classes("w-full gap-2 flex-wrap mt-2"):
                    ui.button(
                        "Registrar gasto",
                        icon="remove_circle_outline",
                        on_click=lambda: ui.navigate.to("/gastos"),
                    ).props("unelevated no-caps").classes(
                        "bg-rose-600 text-white rounded-xl"
                    )
                    ui.button(
                        "Registrar entrada",
                        icon="add_circle_outline",
                        on_click=lambda: ui.navigate.to("/entradas"),
                    ).props("unelevated no-caps").classes(
                        "bg-emerald-600 text-white rounded-xl"
                    )
                    ui.button(
                        "Ver tendencias",
                        icon="bar_chart",
                        on_click=lambda: ui.navigate.to("/tendencias"),
                    ).props("outline no-caps").classes("text-slate-700 rounded-xl")


def _kpi_card(
    title: str,
    value: str,
    icon: str,
    value_color: str,
    icon_bg: str,
) -> None:
    with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100 p-4"):
        with ui.row().classes("items-center justify-between w-full"):
            with ui.column().classes("gap-0.5"):
                ui.label(title).classes(
                    "text-xs font-medium text-slate-500 uppercase tracking-wide"
                )
                ui.label(value).classes(f"text-2xl font-bold {value_color}")
            with ui.element("div").classes(f"p-2.5 rounded-xl {icon_bg}"):
                ui.icon(icon, size="sm").classes(value_color)
