"""Rutas placeholder para las secciones que implementaremos en las próximas fases.

Cada sección se moverá a su propio archivo conforme agreguemos lógica real:
- Fase 4: gastos.py y entradas.py
- Fase 5: gastos_fijos.py
- Fase 6: tendencias.py y predicciones.py
- Fase 7: personalizacion.py
"""

from __future__ import annotations

from nicegui import ui

from app.ui.layout import app_layout

SECTIONS: list[tuple[str, str, str, str, str]] = [
    (
        "/gastos",
        "Gastos",
        "trending_down",
        "Fase 4",
        "Aquí registrarás, editarás y filtrarás tus gastos diarios en colones (₡) guardados en Firestore.",
    ),
    (
        "/entradas",
        "Entradas",
        "trending_up",
        "Fase 4",
        "Aquí registrarás tu salario, ingresos extra y otras entradas en colones (₡).",
    ),
    (
        "/gastos-fijos",
        "Gastos fijos",
        "event_repeat",
        "Fase 5",
        "Aquí administrarás tus pagos recurrentes mensuales (alquiler, servicios, suscripciones, etc.).",
    ),
    (
        "/tendencias",
        "Tendencias",
        "bar_chart",
        "Fase 6",
        "Aquí verás gráficos interactivos de tus gastos e ingresos por mes y por categoría.",
    ),
    (
        "/predicciones",
        "Predicciones",
        "auto_graph",
        "Fase 6",
        "Aquí proyectaremos tu gasto y ahorro del mes según tu historial y tus gastos fijos.",
    ),
    (
        "/personalizacion",
        "Personalización",
        "tune",
        "Fase 7",
        "Aquí configurarás tus categorías propias, presupuestos mensuales y tema claro/oscuro.",
    ),
]


def register_placeholder_pages() -> None:
    """Registra las rutas base de navegación."""
    for path, title, icon, phase, description in SECTIONS:
        _register_single(path, title, icon, phase, description)


def _register_single(
    path: str,
    title: str,
    icon: str,
    phase: str,
    description: str,
) -> None:
    @ui.page(path)
    def page() -> None:
        with app_layout(title, path):
            with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100 p-6"):
                with ui.row().classes("items-center gap-3"):
                    with ui.element("div").classes("p-3 rounded-2xl bg-emerald-50"):
                        ui.icon(icon, size="md").classes("text-emerald-600")
                    with ui.column().classes("gap-0.5"):
                        ui.label(title).classes("text-xl font-bold text-slate-900")
                        ui.badge(f"Próximamente · {phase}", color="emerald-7").classes("w-fit")

                ui.label(description).classes("text-sm text-slate-600 mt-3")

                ui.button(
                    "Volver al inicio",
                    icon="arrow_back",
                    on_click=lambda: ui.navigate.to("/"),
                ).props("outline no-caps").classes("mt-4 rounded-xl text-slate-700")
