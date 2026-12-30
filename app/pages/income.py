"""Página de Entradas ('/entradas')."""

from __future__ import annotations

from typing import Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.ui.layout import app_layout
from app.ui.session import get_current_user, redirect_if_unauthenticated
from app.ui.transactions_view import render_transactions_section


def register_income_page() -> None:
    """Registra la ruta protegida '/entradas'."""

    @ui.page("/entradas")
    def income_page(nuevo: int = 0) -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None

        with app_layout("Entradas", "/entradas"):
            render_transactions_section(
                uid=user.uid,
                kind="income",
                open_new_on_load=bool(nuevo),
            )
