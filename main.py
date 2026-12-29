"""Punto de entrada principal de MyControl (Fase 1).

Ejecutar con:
    python main.py
"""

from __future__ import annotations

from nicegui import ui

from app.config import APP_NAME, APP_PORT, APP_RELOAD, APP_STORAGE_SECRET
from app.firebase_client import check_firebase_connection
from app.utils.formatting import format_crc


@ui.page("/")
def index() -> None:
    """Página inicial de verificación de entorno (Fase 1)."""
    connected, status_message = check_firebase_connection()

    with ui.header().classes("items-center justify-between bg-slate-900 text-white px-6"):
        with ui.row().classes("items-center gap-2"):
            ui.icon("account_balance_wallet", size="sm")
            ui.label(APP_NAME).classes("text-lg font-semibold")
        ui.badge("Fase 1", color="emerald-600")

    with ui.column().classes("w-full max-w-2xl mx-auto p-6 gap-4"):
        ui.label("¡Bienvenido a MyControl!").classes("text-2xl font-bold text-slate-800")
        ui.label(
            "Aplicación de control de finanzas personales construida en Python con NiceGUI y Firestore."
        ).classes("text-slate-600")

        with ui.card().classes("w-full"):
            ui.label("Estado de conexión").classes("text-base font-semibold")
            with ui.row().classes("items-center gap-2 mt-1"):
                ui.icon(
                    "check_circle" if connected else "info",
                    color="positive" if connected else "warning",
                )
                ui.label(status_message).classes("text-sm")

        with ui.card().classes("w-full"):
            ui.label("Prueba de formato de moneda (CRC)").classes("text-base font-semibold")
            ui.label(f"Ejemplo de ingreso: {format_crc(350000)}").classes("text-emerald-700")
            ui.label(f"Ejemplo de gasto: {format_crc(-18500)}").classes("text-rose-700")

        with ui.card().classes("w-full bg-slate-50"):
            ui.label("Próximos pasos").classes("text-base font-semibold")
            ui.label("• Fase 2: Layout responsivo (web + móvil) y configuración PWA").classes("text-sm")
            ui.label("• Fase 3: Registro y login multi-usuario con Firebase Auth").classes("text-sm")
            ui.label("• Fase 4: Ingresar gastos y entradas en Firestore").classes("text-sm")


if __name__ in {"__main__", "__mp_main__"}:
    ui.run(
        title=APP_NAME,
        port=APP_PORT,
        reload=APP_RELOAD,
        storage_secret=APP_STORAGE_SECRET,
    )
