"""Pantalla de acceso: inicio de sesión, registro y recuperación de contraseña."""

from __future__ import annotations

from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.config import APP_NAME
from app.services.auth_service import (
    evaluate_password_rules,
    login_user,
    register_user,
    send_password_reset,
)
from app.services.preferences_service import load_user_preferences
from app.ui.layout import setup_pwa_head
from app.ui.loading import LoadingOverlay, run_with_loading
from app.ui.session import (
    get_current_user,
    save_cached_preferences,
    save_user_session,
)


def register_auth_page() -> None:
    """Registra la ruta pública '/acceso'."""

    @ui.page("/acceso")
    def auth_page() -> Optional[RedirectResponse]:
        if get_current_user() is not None:
            return RedirectResponse("/")

        setup_pwa_head()
        loading_overlay = LoadingOverlay()

        # Diálogo para recuperar contraseña
        with ui.dialog() as reset_dialog, ui.card().classes(
            "w-full max-w-md rounded-2xl p-6 gap-3"
        ):
            ui.label("Recuperar contraseña").classes("text-lg font-bold text-slate-900")
            ui.label(
                "Escribe el correo de tu cuenta y te enviaremos un enlace para crear una contraseña nueva."
            ).classes("text-sm text-slate-600")

            reset_email = (
                ui.input("Correo electrónico", placeholder="ejemplo@correo.com")
                .props("outlined dense type=email autocomplete=email")
                .classes("w-full mt-1")
            )
            reset_feedback = ui.label("").classes("text-sm hidden")

            async def handle_reset() -> None:
                reset_feedback.classes(add="hidden")
                async with run_with_loading(
                    reset_btn,
                    idle_label="Enviar enlace",
                    busy_label="Enviando...",
                ):
                    result = await send_password_reset(reset_email.value or "")
                    if result.ok:
                        ui.notify(result.message, type="positive", position="top")
                        reset_dialog.close()
                    else:
                        reset_feedback.set_text(result.message)
                        reset_feedback.classes(
                            remove="hidden text-emerald-700",
                            add="text-rose-600",
                        )

            reset_email.on("keydown.enter", handle_reset)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancelar", on_click=reset_dialog.close).props(
                    "flat no-caps"
                ).classes("text-slate-600 rounded-xl")
                reset_btn = (
                    ui.button("Enviar enlace", on_click=handle_reset)
                    .props("unelevated no-caps color=primary")
                    .classes("text-white rounded-xl px-4")
                )

        # Contenedor principal centrado (móvil y escritorio)
        with ui.column().classes(
            "w-full min-h-screen items-center justify-center bg-slate-50 px-4 py-8"
        ):
            with ui.column().classes("items-center gap-1 mb-5"):
                with ui.element("div").classes(
                    "w-14 h-14 rounded-2xl bg-slate-900 flex items-center justify-center shadow-md"
                ):
                    ui.icon("account_balance_wallet", size="md").classes("text-emerald-400")
                ui.label(APP_NAME).classes("text-2xl font-bold text-slate-900 mt-1")
                ui.label("Tus finanzas personales en colones (₡)").classes(
                    "text-sm text-slate-500 text-center"
                )

            # La tarjeta se ensancha suavemente en escritorio al pasar a "Crear cuenta"
            auth_card = ui.card().classes(
                "w-full max-w-md rounded-2xl shadow-sm border border-slate-200 p-6 transition-all duration-200"
            )
            with auth_card:
                with ui.tabs().classes("w-full text-emerald-700") as tabs:
                    login_tab = ui.tab("login", label="Iniciar sesión").props("no-caps")
                    register_tab = ui.tab("register", label="Crear cuenta").props("no-caps")

                # Mensaje amigable visible dentro del formulario
                feedback_box = ui.row().classes(
                    "w-full items-center gap-2 rounded-xl px-3 py-2.5 text-sm mt-3 hidden"
                )
                with feedback_box:
                    feedback_icon = ui.icon("error_outline", size="xs")
                    feedback_label = ui.label("").classes("flex-1")

                def show_feedback(message: str, is_error: bool = True) -> None:
                    feedback_label.set_text(message)
                    feedback_icon.props(
                        f"name={'error_outline' if is_error else 'check_circle_outline'}"
                    )
                    if is_error:
                        feedback_box.classes(
                            remove="hidden bg-emerald-50 text-emerald-800 border-emerald-200",
                            add="bg-rose-50 text-rose-700 border border-rose-200",
                        )
                    else:
                        feedback_box.classes(
                            remove="hidden bg-rose-50 text-rose-700 border-rose-200",
                            add="bg-emerald-50 text-emerald-800 border border-emerald-200",
                        )

                def clear_feedback() -> None:
                    feedback_box.classes(add="hidden")

                def on_tab_change(event: Any) -> None:
                    clear_feedback()
                    if event.value == "register":
                        auth_card.classes(remove="max-w-md", add="max-w-3xl")
                    else:
                        auth_card.classes(remove="max-w-3xl", add="max-w-md")

                tabs.on_value_change(on_tab_change)

                with ui.tab_panels(tabs, value=login_tab).classes("w-full bg-transparent p-0"):
                    # --- Panel: Iniciar sesión ---
                    with ui.tab_panel(login_tab).classes("px-0 pt-4 pb-0 gap-3 flex flex-col"):
                        login_email = (
                            ui.input("Correo electrónico", placeholder="ejemplo@correo.com")
                            .props("outlined autocomplete=email type=email")
                            .classes("w-full")
                        )
                        login_password = (
                            ui.input(
                                "Contraseña",
                                password=True,
                                password_toggle_button=True,
                            )
                            .props("outlined autocomplete=current-password")
                            .classes("w-full")
                        )

                        async def handle_login() -> None:
                            clear_feedback()
                            async with run_with_loading(
                                login_btn,
                                idle_label="Entrar a mi cuenta",
                                busy_label="Iniciando sesión...",
                                overlay=loading_overlay,
                                overlay_message="Iniciando tu sesión...",
                            ) as loading_state:
                                result = await login_user(
                                    login_email.value or "",
                                    login_password.value or "",
                                )
                                if result.ok and result.user:
                                    loading_state["keep"] = True
                                    loading_overlay.update_message(
                                        "¡Listo! Abriendo tus finanzas...",
                                        "Cargando tus preferencias",
                                    )
                                    save_user_session(result.user)
                                    prefs_res = await load_user_preferences(
                                        result.user.uid
                                    )
                                    if prefs_res.ok and prefs_res.data is not None:
                                        save_cached_preferences(prefs_res.data)
                                    ui.notify(result.message, type="positive", position="top")
                                    ui.navigate.to("/")
                                else:
                                    show_feedback(result.message, is_error=True)

                        login_email.on("keydown.enter", handle_login)
                        login_password.on("keydown.enter", handle_login)

                        def open_reset_dialog() -> None:
                            reset_email.set_value(login_email.value or "")
                            reset_feedback.classes(add="hidden")
                            reset_dialog.open()

                        with ui.row().classes("w-full justify-end"):
                            ui.button(
                                "¿Olvidaste tu contraseña?",
                                on_click=open_reset_dialog,
                            ).props("flat dense no-caps").classes(
                                "text-xs text-emerald-700"
                            )

                        login_btn = (
                            ui.button("Entrar a mi cuenta", on_click=handle_login)
                            .props("unelevated no-caps color=primary")
                            .classes(
                                "w-full text-white rounded-xl py-2.5 font-semibold mt-1"
                            )
                        )

                    # --- Panel: Crear cuenta (2 columnas en escritorio: formulario + cuadro a la derecha) ---
                    with ui.tab_panel(register_tab).classes("px-0 pt-4 pb-0"):
                        with ui.element("div").classes(
                            "w-full grid grid-cols-1 md:grid-cols-12 gap-5 items-start"
                        ):
                            # Columna izquierda: campos de registro
                            with ui.column().classes("md:col-span-7 w-full gap-3"):
                                reg_name = (
                                    ui.input("Tu nombre", placeholder="Ej. Chris")
                                    .props("outlined autocomplete=name")
                                    .classes("w-full")
                                )
                                reg_email = (
                                    ui.input(
                                        "Correo electrónico",
                                        placeholder="ejemplo@correo.com",
                                    )
                                    .props("outlined autocomplete=email type=email")
                                    .classes("w-full")
                                )
                                reg_password = (
                                    ui.input(
                                        "Contraseña",
                                        password=True,
                                        password_toggle_button=True,
                                    )
                                    .props("outlined autocomplete=new-password")
                                    .classes("w-full")
                                )
                                reg_password_confirm = (
                                    ui.input(
                                        "Confirmar contraseña",
                                        password=True,
                                        password_toggle_button=True,
                                    )
                                    .props("outlined autocomplete=new-password")
                                    .classes("w-full")
                                )

                                async def handle_register() -> None:
                                    clear_feedback()
                                    async with run_with_loading(
                                        reg_btn,
                                        idle_label="Crear mi cuenta",
                                        busy_label="Creando tu cuenta...",
                                        overlay=loading_overlay,
                                        overlay_message="Preparando tu cuenta nueva...",
                                    ) as loading_state:
                                        result = await register_user(
                                            reg_name.value or "",
                                            reg_email.value or "",
                                            reg_password.value or "",
                                            reg_password_confirm.value or "",
                                        )
                                        if result.ok and result.user:
                                            loading_state["keep"] = True
                                            loading_overlay.update_message(
                                                "¡Cuenta creada! Entrando...",
                                                "Preparando tu panel",
                                            )
                                            save_user_session(result.user)
                                            prefs_res = await load_user_preferences(
                                                result.user.uid
                                            )
                                            if (
                                                prefs_res.ok
                                                and prefs_res.data is not None
                                            ):
                                                save_cached_preferences(prefs_res.data)
                                            ui.notify(
                                                result.message,
                                                type="positive",
                                                position="top",
                                            )
                                            ui.navigate.to("/")
                                        else:
                                            show_feedback(result.message, is_error=True)

                                reg_password_confirm.on("keydown.enter", handle_register)

                                reg_btn = (
                                    ui.button("Crear mi cuenta", on_click=handle_register)
                                    .props("unelevated no-caps color=primary")
                                    .classes(
                                        "w-full text-white rounded-xl py-2.5 font-semibold mt-1"
                                    )
                                )

                            # Columna derecha: cuadro interactivo de requisitos de contraseña
                            rules_panel = ui.column().classes(
                                "md:col-span-5 w-full rounded-2xl border border-rose-200 bg-rose-50/40 p-4 gap-3 transition-colors duration-200"
                            )
                            rule_widgets: dict[str, tuple[Any, Any, Any, Any]] = {}
                            progress_bars: list[Any] = []

                            with rules_panel:
                                with ui.row().classes("w-full items-center gap-1.5 no-wrap"):
                                    shield_icon = ui.icon(
                                        "shield", size="xs"
                                    ).classes("text-rose-500 shrink-0")
                                    ui.label("Tu contraseña debe tener").classes(
                                        "text-xs font-bold uppercase tracking-wide text-slate-700"
                                    )

                                # Barra visual de fortaleza en 5 segmentos
                                with ui.element("div").classes(
                                    "w-full grid grid-cols-5 gap-1.5"
                                ):
                                    for _ in range(5):
                                        bar = ui.element("div").classes(
                                            "h-1.5 rounded-full bg-rose-200 transition-colors duration-200"
                                        )
                                        progress_bars.append(bar)

                                # Lista de condiciones con asterisco rojo (*) -> check verde (✓)
                                with ui.column().classes("w-full gap-2 mt-0.5"):
                                    for rule in evaluate_password_rules(""):
                                        row_ui = ui.row().classes(
                                            "w-full items-center gap-2.5 no-wrap"
                                        )
                                        with row_ui:
                                            badge_box = ui.element("div").classes(
                                                "w-5 h-5 rounded-full flex items-center justify-center shrink-0 "
                                                "bg-rose-100 text-rose-600 transition-colors duration-150"
                                            )
                                            with badge_box:
                                                asterisk_lbl = ui.label("*").classes(
                                                    "text-sm font-black leading-none mt-0.5"
                                                )
                                                check_icon = ui.icon(
                                                    "check", size="14px"
                                                ).classes("hidden font-bold")
                                            text_lbl = ui.label(rule.label).classes(
                                                "text-xs text-rose-700 font-medium leading-snug transition-colors duration-150"
                                            )
                                        rule_widgets[rule.key] = (
                                            badge_box,
                                            asterisk_lbl,
                                            check_icon,
                                            text_lbl,
                                        )

                                # Separador e indicador de coincidencia de ambas contraseñas
                                ui.separator().classes("bg-slate-200/80 my-0.5")
                                with ui.row().classes(
                                    "w-full items-center gap-2.5 no-wrap"
                                ):
                                    match_badge = ui.element("div").classes(
                                        "w-5 h-5 rounded-full flex items-center justify-center shrink-0 "
                                        "bg-rose-100 text-rose-600 transition-colors duration-150"
                                    )
                                    with match_badge:
                                        match_asterisk = ui.label("*").classes(
                                            "text-sm font-black leading-none mt-0.5"
                                        )
                                        match_check = ui.icon(
                                            "check", size="14px"
                                        ).classes("hidden font-bold")
                                    match_label = ui.label(
                                        "Ambas contraseñas coinciden"
                                    ).classes(
                                        "text-xs text-rose-700 font-medium leading-snug transition-colors duration-150"
                                    )

                            def _apply_item_state(
                                badge_el: Any,
                                asterisk_el: Any,
                                check_el: Any,
                                label_el: Any,
                                passed: bool,
                            ) -> None:
                                if passed:
                                    badge_el.classes(
                                        remove="bg-rose-100 text-rose-600",
                                        add="bg-emerald-100 text-emerald-700",
                                    )
                                    asterisk_el.classes(add="hidden")
                                    check_el.classes(remove="hidden")
                                    label_el.classes(
                                        remove="text-rose-700",
                                        add="text-emerald-800",
                                    )
                                else:
                                    badge_el.classes(
                                        remove="bg-emerald-100 text-emerald-700",
                                        add="bg-rose-100 text-rose-600",
                                    )
                                    asterisk_el.classes(remove="hidden")
                                    check_el.classes(add="hidden")
                                    label_el.classes(
                                        remove="text-emerald-800",
                                        add="text-rose-700",
                                    )

                            def update_password_checklist() -> None:
                                pwd = reg_password.value or ""
                                confirm = reg_password_confirm.value or ""
                                statuses = evaluate_password_rules(pwd)
                                passed_count = sum(1 for s in statuses if s.passed)

                                for status in statuses:
                                    badge_el, ast_el, chk_el, lbl_el = rule_widgets[
                                        status.key
                                    ]
                                    _apply_item_state(
                                        badge_el, ast_el, chk_el, lbl_el, status.passed
                                    )

                                # Actualizar segmentos de progreso
                                for idx, bar in enumerate(progress_bars):
                                    if idx < passed_count:
                                        bar.classes(
                                            remove="bg-rose-200",
                                            add="bg-emerald-500",
                                        )
                                    else:
                                        bar.classes(
                                            remove="bg-emerald-500",
                                            add="bg-rose-200",
                                        )

                                # Coincidencia de confirmación
                                passwords_match = bool(pwd) and pwd == confirm
                                _apply_item_state(
                                    match_badge,
                                    match_asterisk,
                                    match_check,
                                    match_label,
                                    passwords_match,
                                )

                                # Color general del cuadro según progreso completo
                                all_ready = passed_count == 5 and passwords_match
                                if all_ready:
                                    rules_panel.classes(
                                        remove="border-rose-200 bg-rose-50/40",
                                        add="border-emerald-200 bg-emerald-50/50",
                                    )
                                    shield_icon.classes(
                                        remove="text-rose-500",
                                        add="text-emerald-600",
                                    )
                                else:
                                    rules_panel.classes(
                                        remove="border-emerald-200 bg-emerald-50/50",
                                        add="border-rose-200 bg-rose-50/40",
                                    )
                                    shield_icon.classes(
                                        remove="text-emerald-600",
                                        add="text-rose-500",
                                    )

                            reg_password.on_value_change(
                                lambda _: update_password_checklist()
                            )
                            reg_password_confirm.on_value_change(
                                lambda _: update_password_checklist()
                            )
