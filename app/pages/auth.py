"""Pantalla de acceso: inicio de sesión, registro y recuperación de contraseña."""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.config import APP_NAME
from app.services.auth_service import login_user, register_user, send_password_reset
from app.ui.layout import setup_pwa_head
from app.ui.session import get_current_user, save_user_session


def register_auth_page() -> None:
    """Registra la ruta pública '/acceso'."""

    @ui.page("/acceso")
    def auth_page() -> Optional[RedirectResponse]:
        if get_current_user() is not None:
            return RedirectResponse("/")

        setup_pwa_head()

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
                reset_btn.disable()
                reset_feedback.classes(add="hidden")
                try:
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
                finally:
                    reset_btn.enable()

            reset_email.on("keydown.enter", handle_reset)

            with ui.row().classes("w-full justify-end gap-2 mt-2"):
                ui.button("Cancelar", on_click=reset_dialog.close).props(
                    "flat no-caps"
                ).classes("text-slate-600 rounded-xl")
                reset_btn = (
                    ui.button("Enviar enlace", on_click=handle_reset)
                    .props("unelevated no-caps")
                    .classes("bg-emerald-600 text-white rounded-xl px-4")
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

            with ui.card().classes(
                "w-full max-w-md rounded-2xl shadow-sm border border-slate-200 p-6"
            ):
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

                tabs.on_value_change(lambda _: clear_feedback())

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
                            login_btn.disable()
                            try:
                                result = await login_user(
                                    login_email.value or "",
                                    login_password.value or "",
                                )
                                if result.ok and result.user:
                                    save_user_session(result.user)
                                    ui.notify(result.message, type="positive", position="top")
                                    ui.navigate.to("/")
                                else:
                                    show_feedback(result.message, is_error=True)
                            finally:
                                login_btn.enable()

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
                            .props("unelevated no-caps")
                            .classes(
                                "w-full bg-emerald-600 text-white rounded-xl py-2.5 font-semibold mt-1"
                            )
                        )

                    # --- Panel: Crear cuenta ---
                    with ui.tab_panel(register_tab).classes(
                        "px-0 pt-4 pb-0 gap-3 flex flex-col"
                    ):
                        reg_name = (
                            ui.input("Tu nombre", placeholder="Ej. Chris")
                            .props("outlined autocomplete=name")
                            .classes("w-full")
                        )
                        reg_email = (
                            ui.input("Correo electrónico", placeholder="ejemplo@correo.com")
                            .props("outlined autocomplete=email type=email")
                            .classes("w-full")
                        )
                        reg_password = (
                            ui.input(
                                "Contraseña (mínimo 6 caracteres)",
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
                            reg_btn.disable()
                            try:
                                result = await register_user(
                                    reg_name.value or "",
                                    reg_email.value or "",
                                    reg_password.value or "",
                                    reg_password_confirm.value or "",
                                )
                                if result.ok and result.user:
                                    save_user_session(result.user)
                                    ui.notify(result.message, type="positive", position="top")
                                    ui.navigate.to("/")
                                else:
                                    show_feedback(result.message, is_error=True)
                            finally:
                                reg_btn.enable()

                        reg_password_confirm.on("keydown.enter", handle_register)

                        reg_btn = (
                            ui.button("Crear mi cuenta", on_click=handle_register)
                            .props("unelevated no-caps")
                            .classes(
                                "w-full bg-emerald-600 text-white rounded-xl py-2.5 font-semibold mt-2"
                            )
                        )
