"""Layout responsivo (Web + Móvil PWA) con soporte completo de Modo Oscuro y cierre móvil."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from nicegui import ui

from app.config import APP_NAME
from app.services.preferences_service import (
    load_user_preferences,
    save_profile_and_appearance,
)
from app.ui.session import (
    clear_user_session,
    get_cached_preferences,
    get_current_user,
    has_cached_preferences,
    save_cached_preferences,
)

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


def setup_pwa_head(
    accent_hex: str = "#059669",
    dark_mode: bool = False,
) -> ui.dark_mode:
    """Configura colores, modo oscuro integral, metadatos PWA y Service Worker."""
    ui.colors(primary=accent_hex, positive="#059669", negative="#e11d48")
    dark_ctrl = ui.dark_mode(value=dark_mode)
    ui.add_head_html(
        f"""
        <link rel="manifest" href="/static/manifest.json" />
        <link rel="icon" type="image/svg+xml" href="/static/icons/icon.svg" />
        <link rel="icon" type="image/png" sizes="192x192" href="/static/icons/icon-192.png" />
        <link rel="apple-touch-icon" sizes="180x180" href="/static/icons/apple-touch-icon.png" />
        <meta name="theme-color" content="{accent_hex}" />
        <meta name="mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-capable" content="yes" />
        <meta name="apple-mobile-web-app-status-bar-style" content="black-translucent" />
        <meta name="apple-mobile-web-app-title" content="MyControl" />
        <script>
          if ("serviceWorker" in navigator) {{
            window.addEventListener("load", () => {{
              navigator.serviceWorker.register("/sw.js").catch(() => {{}});
            }});
          }}
        </script>
        <style>
          :root {{
            --mc-accent: {accent_hex};
          }}
          body {{
            background-color: #f8fafc;
            color: #0f172a;
          }}
          .mc-surface {{
            background-color: #ffffff;
          }}
          .mc-surface-muted {{
            background-color: #f8fafc;
          }}
          .mc-nav-active {{
            background-color: color-mix(in srgb, var(--mc-accent) 15%, transparent) !important;
            color: var(--mc-accent) !important;
            font-weight: 600;
          }}

          /* === Modo Oscuro Integral (tarjetas, menú lateral, barra móvil, campos e insignias) === */
          body.body--dark {{
            background-color: #0b1120 !important;
            color: #e2e8f0 !important;
          }}
          body.body--dark .mc-surface,
          body.body--dark .q-drawer,
          body.body--dark .q-drawer__content,
          body.body--dark .q-footer,
          body.body--dark .q-card,
          body.body--dark .q-menu {{
            background: #111827 !important;
            background-color: #111827 !important;
            border-color: #1f2937 !important;
            color: #f1f5f9 !important;
          }}
          body.body--dark .mc-surface-muted,
          body.body--dark .bg-slate-50,
          body.body--dark .bg-slate-100 {{
            background-color: #1e293b !important;
          }}
          body.body--dark .border-slate-100,
          body.body--dark .border-slate-200,
          body.body--dark .border-slate-200\\/80,
          body.body--dark .q-drawer--bordered {{
            border-color: #1f2937 !important;
          }}
          body.body--dark .text-slate-900,
          body.body--dark .text-slate-800 {{
            color: #f8fafc !important;
          }}
          body.body--dark .text-slate-700,
          body.body--dark .text-slate-600 {{
            color: #cbd5e1 !important;
          }}
          body.body--dark .text-slate-500,
          body.body--dark .text-slate-400 {{
            color: #94a3b8 !important;
          }}
          body.body--dark .hover\\:bg-slate-100:hover {{
            background-color: #1e293b !important;
          }}
          body.body--dark .hover\\:bg-rose-50:hover {{
            background-color: rgba(244, 63, 94, 0.14) !important;
          }}

          /* Campos Quasar (inputs y selects) legibles en modo oscuro */
          body.body--dark .q-field__native,
          body.body--dark .q-field__prefix,
          body.body--dark .q-field__suffix,
          body.body--dark .q-field__input {{
            color: #f8fafc !important;
          }}
          body.body--dark .q-field__label {{
            color: #94a3b8 !important;
          }}
          body.body--dark .q-field--outlined .q-field__control:before {{
            border-color: #334155 !important;
          }}

          /* Fondos suaves semánticos (verde, rosa y ámbar) adaptados a modo oscuro */
          body.body--dark .bg-emerald-50,
          body.body--dark .bg-emerald-100 {{
            background-color: rgba(16, 185, 129, 0.15) !important;
            border-color: rgba(16, 185, 129, 0.32) !important;
          }}
          body.body--dark .text-emerald-700,
          body.body--dark .text-emerald-800,
          body.body--dark .text-emerald-900 {{
            color: #34d399 !important;
          }}
          body.body--dark .bg-rose-50,
          body.body--dark .bg-rose-100 {{
            background-color: rgba(244, 63, 94, 0.15) !important;
            border-color: rgba(244, 63, 94, 0.32) !important;
          }}
          body.body--dark .text-rose-600,
          body.body--dark .text-rose-700,
          body.body--dark .text-rose-800,
          body.body--dark .text-rose-900 {{
            color: #fb7185 !important;
          }}
          body.body--dark .bg-amber-50,
          body.body--dark .bg-amber-100 {{
            background-color: rgba(245, 158, 11, 0.15) !important;
            border-color: rgba(245, 158, 11, 0.32) !important;
          }}
          body.body--dark .text-amber-700,
          body.body--dark .text-amber-800,
          body.body--dark .text-amber-900 {{
            color: #fbbf24 !important;
          }}
        </style>
        """
    )
    return dark_ctrl


def _handle_logout() -> None:
    clear_user_session()
    ui.notify(
        "Cerraste tu sesión correctamente. ¡Hasta pronto!",
        type="info",
        position="top",
    )
    ui.navigate.to("/acceso")


@contextmanager
def app_layout(page_title: str, active_path: str) -> Iterator[None]:
    """Envuelve el contenido de cada página con el cascarón visual común."""
    user = get_current_user()
    prefs = get_cached_preferences()
    dark_ctrl = setup_pwa_head(
        accent_hex=prefs.accent_hex,
        dark_mode=prefs.dark_mode,
    )

    if user is not None and not has_cached_preferences():
        async def _warm_prefs() -> None:
            res = await load_user_preferences(user.uid)
            if res.ok and res.data is not None:
                save_cached_preferences(res.data)
                dark_ctrl.set_value(res.data.dark_mode)

        ui.timer(0.05, _warm_prefs, once=True)

    user_name = user.name if user else "Mi cuenta"
    user_email = user.email if user else ""
    user_initial = user_name[0].upper() if user_name else "M"

    # value=None: abierto fijo en compu (>=1024px) y cerrado automático en celular (<1024px)
    with ui.left_drawer(value=None, bordered=True).props("breakpoint=1024").classes(
        "mc-surface w-64 px-3 py-4 flex flex-col justify-between"
    ) as drawer:

        async def _navigate_from_drawer(target_path: str) -> None:
            try:
                is_mobile = await ui.run_javascript(
                    "window.innerWidth < 1024", timeout=1.0
                )
            except Exception:
                is_mobile = True
            if is_mobile:
                drawer.hide()
            if target_path != active_path:
                ui.navigate.to(target_path)

        with ui.column().classes("w-full gap-0"):
            with ui.row().classes(
                "items-center gap-2 px-2 pb-4 mb-2 border-b border-slate-100 w-full"
            ):
                ui.icon("account_balance_wallet", size="sm", color="primary")
                with ui.column().classes("gap-0"):
                    ui.label(APP_NAME).classes(
                        "text-base font-bold text-slate-900 leading-tight"
                    )
                    ui.label("Finanzas en ₡").classes("text-xs text-slate-500")

            with ui.column().classes("w-full gap-1"):
                for label, path, icon in NAV_ITEMS:
                    is_active = path == active_path
                    btn_classes = (
                        "w-full justify-start rounded-xl px-3 py-2.5 text-sm normal-case "
                        + (
                            "mc-nav-active"
                            if is_active
                            else "text-slate-600 hover:bg-slate-100"
                        )
                    )
                    with ui.button(
                        on_click=lambda p=path: _navigate_from_drawer(p),
                    ).props("flat no-caps align=left").classes(btn_classes):
                        ui.icon(icon, size="xs").classes("mr-3")
                        ui.label(label)

        # Pie del menú lateral con datos del usuario y botón para salir
        with ui.column().classes("w-full pt-3 mt-4 border-t border-slate-100 gap-2"):
            with ui.row().classes("items-center gap-2.5 px-2 w-full no-wrap"):
                with ui.element("div").classes(
                    "w-9 h-9 rounded-full font-bold flex items-center justify-center text-sm shrink-0 text-white"
                ).style(f"background-color: {prefs.accent_hex}"):
                    ui.label(user_initial)
                with ui.column().classes("gap-0 min-w-0 flex-1"):
                    ui.label(user_name).classes(
                        "text-sm font-semibold text-slate-800 truncate w-full"
                    )
                    if user_email:
                        ui.label(user_email).classes(
                            "text-xs text-slate-500 truncate w-full"
                        )

            with ui.button(on_click=_handle_logout).props(
                "flat no-caps align=left"
            ).classes(
                "w-full justify-start rounded-xl px-3 py-2 text-sm text-rose-600 hover:bg-rose-50"
            ):
                ui.icon("logout", size="xs").classes("mr-3")
                ui.label("Cerrar sesión")

    async def _toggle_quick_theme() -> None:
        current_prefs = get_cached_preferences()
        new_dark = not bool(dark_ctrl.value)
        dark_ctrl.set_value(new_dark)
        theme_btn.props(f"icon={'light_mode' if new_dark else 'dark_mode'}")
        current_prefs.dark_mode = new_dark
        if user is not None and not current_prefs.display_name:
            current_prefs.display_name = user.name
        save_cached_preferences(current_prefs)
        if user is not None:
            await save_profile_and_appearance(
                user.uid,
                display_name=current_prefs.display_name or user.name,
                dark_mode=new_dark,
                accent_key=current_prefs.accent_key,
            )
        # Si la página tiene gráficos interactivos, recarga suave para ajustar sus ejes
        if active_path in ("/tendencias", "/predicciones", "/personalizacion"):
            ui.navigate.to(active_path)

    with ui.header().classes(
        "items-center justify-between bg-slate-900 text-white px-4 h-14 shadow-sm"
    ):
        with ui.row().classes("items-center gap-2"):
            ui.button(
                icon="menu",
                on_click=drawer.toggle,
            ).props("flat round dense color=white")
            ui.label(page_title).classes("text-base font-semibold")

        with ui.row().classes("items-center gap-1"):
            ui.badge("CRC ₡", color="primary").classes("text-xs font-medium mr-1")
            theme_btn = (
                ui.button(
                    icon="light_mode" if prefs.dark_mode else "dark_mode",
                    on_click=_toggle_quick_theme,
                )
                .props("flat round dense color=white")
                .tooltip("Cambiar modo claro / oscuro")
            )
            ui.button(
                icon="tune",
                on_click=lambda: ui.navigate.to("/personalizacion"),
            ).props("flat round dense color=white").tooltip("Personalización")
            ui.button(
                icon="logout",
                on_click=_handle_logout,
            ).props("flat round dense color=white").tooltip("Cerrar sesión")

    # Contenedor principal con margen inferior extra en móvil para no tapar contenido
    with ui.column().classes("w-full max-w-5xl mx-auto p-4 md:p-6 pb-24 md:pb-8 gap-4"):
        yield

    # Barra de navegación inferior exclusiva para celular / tablet angosta
    with ui.footer().classes(
        "md:hidden mc-surface border-t border-slate-200 px-1 py-1.5 shadow-lg"
    ):
        with ui.row().classes("w-full items-center justify-around no-wrap gap-0"):
            for label, path, icon in MOBILE_NAV_ITEMS:
                is_active = path == active_path
                color_style = (
                    f"color: {prefs.accent_hex}; font-weight: 600;"
                    if is_active
                    else ""
                )
                base_cls = "" if is_active else "text-slate-500"
                with ui.button(
                    on_click=lambda p=path: ui.navigate.to(p),
                ).props("flat no-caps dense").classes(
                    f"flex-col items-center px-2 py-1 min-w-0 {base_cls}"
                ).style(color_style):
                    ui.icon(icon, size="xs")
                    ui.label(label).classes("text-[10px] leading-tight mt-0.5")
