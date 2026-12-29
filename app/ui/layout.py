"""Layout responsivo (Web + Móvil PWA) para MyControl.

Incluye:
- Metadatos PWA y registro del Service Worker.
- Barra superior (header) con botón de menú.
- Menú lateral (drawer) para escritorio y acceso completo en móvil.
- Barra inferior (footer) solo visible en pantallas pequeñas (móvil).
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from nicegui import ui

from app.config import APP_NAME

NAV_ITEMS: list[tuple[str, str, str]] = [
    ("Inicio", "/", "dashboard"),
    ("Gastos", "/gastos", "trending_down"),
    ("Entradas", "/entradas", "trending_up"),
    ("Gastos fijos", "/gastos-fijos", "event_repeat"),
    ("Tendencias", "/tendencias", "bar_chart"),
    ("Predicciones", "/predicciones", "auto_graph"),
    ("Personalización", "/personalizacion", "tune"),
]

# Accesos rápidos para la barra inferior en celular
MOBILE_NAV_ITEMS: list[tuple[str, str, str]] = [
    ("Inicio", "/", "dashboard"),
    ("Gastos", "/gastos", "trending_down"),
    ("Entradas", "/entradas", "trending_up"),
    ("Tendencias", "/tendencias", "bar_chart"),
    ("Ajustes", "/personalizacion", "tune"),
]


def setup_pwa_head() -> None:
    """Agrega metadatos PWA y registra el Service Worker en cada página."""
    ui.add_head_html(
        """
        <link rel="manifest" href="/static/manifest.json" />
        <link rel="icon" type="image/svg+xml" href="/static/icons/icon.svg" />
        <link rel="apple-touch-icon" href="/static/icons/icon.svg" />
        <meta name="theme-color" content="#059669" />
        <meta name="mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
        <meta name="apple-mobile-web-app-title" content="MyControl" />
        <script>
          if ("serviceWorker" in navigator) {
            window.addEventListener("load", () => {
              navigator.serviceWorker.register("/sw.js").catch((err) => {
                console.warn("Service worker no registrado:", err);
              });
            });
          }
        </script>
        <style>
          body {
            background-color: #f8fafc;
          }
          .mc-nav-active {
            background-color: #ecfdf5 !important;
            color: #047857 !important;
            font-weight: 600;
          }
        </style>
        """
    )


@contextmanager
def app_layout(page_title: str, active_path: str) -> Iterator[None]:
    """Envuelve el contenido de cada página con el cascarón visual común."""
    setup_pwa_head()

    with ui.left_drawer(value=True, bordered=True).props("breakpoint=1024").classes(
        "bg-white w-64 px-3 py-4"
    ) as drawer:
        with ui.row().classes("items-center gap-2 px-2 pb-4 mb-2 border-b border-slate-100"):
            ui.icon("account_balance_wallet", size="sm").classes("text-emerald-600")
            with ui.column().classes("gap-0"):
                ui.label(APP_NAME).classes("text-base font-bold text-slate-900 leading-tight")
                ui.label("Finanzas en ₡").classes("text-xs text-slate-500")

        with ui.column().classes("w-full gap-1"):
            for label, path, icon in NAV_ITEMS:
                is_active = path == active_path
                btn_classes = (
                    "w-full justify-start rounded-xl px-3 py-2.5 text-sm normal-case "
                    + ("mc-nav-active" if is_active else "text-slate-600 hover:bg-slate-100")
                )
                with ui.button(
                    on_click=lambda p=path: ui.navigate.to(p),
                ).props("flat no-caps align=left").classes(btn_classes):
                    ui.icon(icon, size="xs").classes("mr-3")
                    ui.label(label)

    with ui.header().classes(
        "items-center justify-between bg-slate-900 text-white px-4 h-14 shadow-sm"
    ):
        with ui.row().classes("items-center gap-2"):
            ui.button(
                icon="menu",
                on_click=drawer.toggle,
            ).props("flat round dense color=white")
            ui.label(page_title).classes("text-base font-semibold")

        with ui.row().classes("items-center gap-2"):
            ui.badge("CRC ₡", color="emerald-7").classes("text-xs font-medium")

    # Contenedor principal con margen inferior extra en móvil para no tapar contenido
    with ui.column().classes("w-full max-w-5xl mx-auto p-4 md:p-6 pb-24 md:pb-8 gap-4"):
        yield

    # Barra de navegación inferior exclusiva para celular / tablet angosta
    with ui.footer().classes(
        "md:hidden bg-white border-t border-slate-200 px-1 py-1.5 shadow-lg"
    ):
        with ui.row().classes("w-full items-center justify-around no-wrap gap-0"):
            for label, path, icon in MOBILE_NAV_ITEMS:
                is_active = path == active_path
                color_cls = "text-emerald-600" if is_active else "text-slate-500"
                with ui.button(
                    on_click=lambda p=path: ui.navigate.to(p),
                ).props("flat no-caps dense").classes(
                    f"flex-col items-center px-2 py-1 min-w-0 {color_cls}"
                ):
                    ui.icon(icon, size="xs")
                    ui.label(label).classes("text-[10px] leading-tight mt-0.5")
