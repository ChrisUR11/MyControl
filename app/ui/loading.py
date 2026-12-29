"""Componentes reutilizables de estado de carga (botones y pantalla de espera).

Evita que la persona sienta que la aplicación se quedó congelada mientras
se procesa una solicitud. Todos los textos mostrados son claros y cotidianos.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from nicegui import ui


class LoadingOverlay:
    """Capa visual de espera centrada con mensaje amigable."""

    def __init__(self) -> None:
        self._backdrop = ui.element("div").classes(
            "fixed inset-0 z-50 bg-slate-900/40 backdrop-blur-[2px] "
            "flex items-center justify-center px-4 hidden"
        )
        with self._backdrop:
            with ui.card().classes(
                "rounded-2xl shadow-xl border border-slate-100 bg-white "
                "px-7 py-6 items-center gap-3 max-w-xs w-full text-center"
            ):
                ui.spinner(size="2.5rem", color="primary")
                self._title = ui.label("Procesando...").classes(
                    "text-base font-semibold text-slate-800"
                )
                self._subtitle = ui.label("Un momento por favor").classes(
                    "text-xs text-slate-500"
                )

    def show(
        self,
        message: str = "Procesando...",
        subtitle: str = "Un momento por favor",
    ) -> None:
        """Muestra la capa de carga con un mensaje claro."""
        self._title.set_text(message)
        self._subtitle.set_text(subtitle)
        self._backdrop.classes(remove="hidden")

    def update_message(
        self,
        message: str,
        subtitle: Optional[str] = None,
    ) -> None:
        """Actualiza el texto mientras la capa sigue visible."""
        self._title.set_text(message)
        if subtitle is not None:
            self._subtitle.set_text(subtitle)

    def hide(self) -> None:
        """Oculta la capa de carga."""
        self._backdrop.classes(add="hidden")


def set_button_loading(
    button: ui.button,
    loading: bool,
    idle_label: str,
    busy_label: str,
) -> None:
    """Cambia el estado visual del botón (color, texto y animación de giro)."""
    if loading:
        button.set_text(busy_label)
        button.props(add="loading color=blue-grey-8")
        button.disable()
    else:
        button.set_text(idle_label)
        button.props(remove="loading", add="color=primary")
        button.enable()


@asynccontextmanager
async def run_with_loading(
    button: ui.button,
    *,
    idle_label: str,
    busy_label: str,
    overlay: Optional[LoadingOverlay] = None,
    overlay_message: Optional[str] = None,
) -> AsyncIterator[dict[str, bool]]:
    """Activa botón + pantalla de carga y los restaura salvo que `state['keep'] = True`.

    Usar `state['keep'] = True` cuando una acción fue exitosa y se está navegando
    a otra pantalla, para que la animación continúe suave hasta abrir la nueva vista.
    """
    state = {"keep": False}
    set_button_loading(button, True, idle_label, busy_label)
    if overlay is not None:
        overlay.show(overlay_message or busy_label)

    # Cede un instante al navegador para que pinte de inmediato la animación
    await asyncio.sleep(0.03)

    try:
        yield state
    finally:
        if not state["keep"]:
            set_button_loading(button, False, idle_label, busy_label)
            if overlay is not None:
                overlay.hide()
