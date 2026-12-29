"""Página principal (Inicio / Resumen)."""

from __future__ import annotations

from nicegui import ui

from app.firebase_client import check_firebase_connection
from app.ui.layout import app_layout
from app.utils.formatting import format_crc


def register_dashboard_page() -> None:
    """Registra la ruta '/' del panel principal."""

    @ui.page("/")
    def index() -> None:
        connected, status_message = check_firebase_connection()

        with app_layout("Inicio", "/"):
            with ui.column().classes("gap-1"):
                ui.label("Resumen general").classes("text-2xl font-bold text-slate-900")
                ui.label(
                    "Vista previa del tablero. En la Fase 4 conectaremos estos números a tus datos reales en Firestore."
                ).classes("text-sm text-slate-500")

            # Tarjetas KPI responsivas (1 col en cel, 3 col en compu)
            with ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-3 gap-4"
            ):
                _kpi_card("Balance del mes", format_crc(0), "account_balance", "text-slate-900", "bg-slate-100")
                _kpi_card("Entradas", format_crc(0), "trending_up", "text-emerald-700", "bg-emerald-50")
                _kpi_card("Gastos", format_crc(0), "trending_down", "text-rose-700", "bg-rose-50")

            with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100"):
                with ui.row().classes("items-center justify-between w-full"):
                    ui.label("Estado de Firebase").classes("text-base font-semibold text-slate-800")
                    ui.badge(
                        "Conectado" if connected else "Pendiente",
                        color="positive" if connected else "warning",
                    )
                with ui.row().classes("items-center gap-2 mt-1"):
                    ui.icon(
                        "check_circle" if connected else "info",
                        color="positive" if connected else "warning",
                    )
                    ui.label(status_message).classes("text-sm text-slate-600")

            with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100"):
                ui.label("Accesos rápidos").classes("text-base font-semibold text-slate-800")
                with ui.row().classes("w-full gap-2 flex-wrap mt-2"):
                    ui.button(
                        "Registrar gasto",
                        icon="remove_circle_outline",
                        on_click=lambda: ui.navigate.to("/gastos"),
                    ).props("unelevated no-caps").classes("bg-rose-600 text-white rounded-xl")
                    ui.button(
                        "Registrar entrada",
                        icon="add_circle_outline",
                        on_click=lambda: ui.navigate.to("/entradas"),
                    ).props("unelevated no-caps").classes("bg-emerald-600 text-white rounded-xl")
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
                ui.label(title).classes("text-xs font-medium text-slate-500 uppercase tracking-wide")
                ui.label(value).classes(f"text-2xl font-bold {value_color}")
            with ui.element("div").classes(f"p-2.5 rounded-xl {icon_bg}"):
                ui.icon(icon, size="sm").classes(value_color)
