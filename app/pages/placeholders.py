"""Rutas base para las secciones que completaremos en las próximas etapas.

Todas las rutas están protegidas por inicio de sesión y usan lenguaje
claro y cotidiano (sin términos técnicos).
"""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.ui.layout import app_layout
from app.ui.session import redirect_if_unauthenticated

SECTIONS: list[tuple[str, str, str, str]] = [
    (
        "/gastos",
        "Gastos",
        "trending_down",
        "Aquí podrás anotar, editar y consultar tus gastos diarios en colones (₡).",
    ),
    (
        "/entradas",
        "Entradas",
        "trending_up",
        "Aquí podrás registrar tu salario, ingresos extra y cualquier otra entrada de dinero.",
    ),
    (
        "/gastos-fijos",
        "Gastos fijos",
        "event_repeat",
        "Aquí podrás organizar tus pagos mensuales fijos como alquiler, recibos y suscripciones.",
    ),
    (
        "/tendencias",
        "Tendencias",
        "bar_chart",
        "Aquí verás gráficos claros para entender en qué se va tu dinero mes a mes.",
    ),
    (
        "/predicciones",
        "Predicciones",
        "auto_graph",
        "Aquí verás una estimación de cuánto gastarás y cuánto podrás ahorrar al cierre del mes.",
    ),
    (
        "/personalizacion",
        "Personalización",
        "tune",
        "Aquí podrás crear tus propias categorías, definir presupuestos y ajustar la apariencia.",
    ),
]


def register_placeholder_pages() -> None:
    """Registra las rutas base de navegación protegidas."""
    for path, title, icon, description in SECTIONS:
        _register_single(path, title, icon, description)


def _register_single(
    path: str,
    title: str,
    icon: str,
    description: str,
) -> None:
    @ui.page(path)
    def page() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        with app_layout(title, path):
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-6"
            ):
                with ui.row().classes("items-center gap-3"):
                    with ui.element("div").classes("p-3 rounded-2xl bg-emerald-50"):
                        ui.icon(icon, size="md").classes("text-emerald-600")
                    with ui.column().classes("gap-0.5"):
                        ui.label(title).classes("text-xl font-bold text-slate-900")
                        ui.badge("Próximamente disponible", color="emerald-7").classes(
                            "w-fit"
                        )

                ui.label(description).classes("text-sm text-slate-600 mt-3")

                ui.button(
                    "Volver al inicio",
                    icon="arrow_back",
                    on_click=lambda: ui.navigate.to("/"),
                ).props("outline no-caps").classes("mt-4 rounded-xl text-slate-700")
