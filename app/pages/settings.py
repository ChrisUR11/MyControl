"""Página de Personalización ('/personalizacion'): perfil, apariencia, metas y categorías."""

from __future__ import annotations

from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.categories import EXPENSE_CATEGORIES, INCOME_CATEGORIES
from app.services.preferences_service import (
    ACCENT_PALETTE,
    CUSTOM_CATEGORY_ICONS,
    UserPreferences,
    add_custom_category,
    load_user_preferences,
    remove_custom_category,
    save_monthly_goals,
    save_profile_and_appearance,
)
from app.ui.layout import app_layout
from app.ui.loading import run_with_loading
from app.ui.session import (
    get_cached_preferences,
    get_current_user,
    redirect_if_unauthenticated,
    save_cached_preferences,
)


def register_settings_page() -> None:
    """Registra la ruta protegida '/personalizacion'."""

    @ui.page("/personalizacion")
    def settings_page() -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None
        uid = user.uid

        cached = get_cached_preferences()
        if not cached.display_name:
            cached.display_name = user.name

        state: dict[str, Any] = {
            "prefs": cached,
            "selected_accent": cached.accent_key,
            "selected_icon": CUSTOM_CATEGORY_ICONS[0][0],
            "cat_kind": "expense",
        }

        with app_layout("Personalización", "/personalizacion"):
            with ui.column().classes("gap-0.5"):
                ui.label("Personaliza tu experiencia").classes(
                    "text-2xl font-bold text-slate-900"
                )
                ui.label(
                    "Adapta los colores, tus metas mensuales y tus categorías a tu estilo de vida."
                ).classes("text-sm text-slate-500")

            # --- 1. Perfil y Apariencia ---
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-5 sm:p-6 gap-4"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("palette", size="sm", color="primary")
                    ui.label("Perfil y apariencia").classes(
                        "text-lg font-bold text-slate-900"
                    )

                with ui.element("div").classes(
                    "w-full grid grid-cols-1 md:grid-cols-2 gap-4 items-center"
                ):
                    name_input = (
                        ui.input(
                            "Cómo quieres que te llamemos",
                            value=cached.display_name or user.name,
                            placeholder="Ej. Chris",
                        )
                        .props("outlined maxlength=50")
                        .classes("w-full")
                    )

                    with ui.row().classes(
                        "w-full items-center justify-between rounded-xl border border-slate-200 px-4 py-2.5"
                    ):
                        with ui.column().classes("gap-0"):
                            ui.label("Modo oscuro").classes(
                                "text-sm font-semibold text-slate-800"
                            )
                            ui.label("Descansa la vista en ambientes con poca luz").classes(
                                "text-xs text-slate-500"
                            )

                        def on_dark_toggle(e: Any) -> None:
                            is_dark = bool(e.value)
                            ui.run_javascript(
                                f"document.body.classList.toggle('body--dark', {'true' if is_dark else 'false'});"
                                f"document.body.classList.toggle('body--light', {'false' if is_dark else 'true'});"
                            )

                        dark_switch = ui.switch(
                            value=cached.dark_mode,
                            on_change=on_dark_toggle,
                        ).props("color=primary")

                # Selector táctil de color principal
                with ui.column().classes("w-full gap-2"):
                    ui.label("Color principal de la aplicación").classes(
                        "text-sm font-semibold text-slate-800"
                    )
                    swatches_row = ui.row().classes("items-center gap-3 flex-wrap")

                def render_swatches() -> None:
                    swatches_row.clear()
                    with swatches_row:
                        for key, label, hex_code in ACCENT_PALETTE:
                            is_sel = state["selected_accent"] == key
                            btn_cls = (
                                "font-semibold"
                                if is_sel
                                else "border border-slate-200 opacity-85 hover:opacity-100"
                            )
                            btn_style = (
                                f"border: 2px solid {hex_code}; "
                                f"background-color: color-mix(in srgb, {hex_code} 16%, transparent);"
                                if is_sel
                                else ""
                            )

                            def pick_color(k: str = key, hx: str = hex_code) -> None:
                                state["selected_accent"] = k
                                ui.colors(
                                    primary=hx,
                                    positive="#059669",
                                    negative="#e11d48",
                                )
                                render_swatches()

                            with ui.button(on_click=pick_color).props(
                                "flat no-caps"
                            ).classes(
                                f"mc-surface rounded-xl px-3 py-2 gap-2 items-center {btn_cls}"
                            ).style(btn_style):
                                with ui.element("div").classes(
                                    "w-5 h-5 rounded-full flex items-center justify-center text-white"
                                ).style(f"background-color: {hex_code}"):
                                    if is_sel:
                                        ui.icon("check", size="13px")
                                ui.label(label).classes("text-xs text-slate-800")

                render_swatches()

                async def handle_save_appearance() -> None:
                    async with run_with_loading(
                        save_app_btn,
                        idle_label="Guardar apariencia y perfil",
                        busy_label="Guardando...",
                    ):
                        res = await save_profile_and_appearance(
                            uid,
                            display_name=name_input.value or "",
                            dark_mode=bool(dark_switch.value),
                            accent_key=state["selected_accent"],
                        )
                        if not res.ok or res.data is None:
                            ui.notify(res.message, type="negative", position="top")
                            return

                        prefs: UserPreferences = state["prefs"]
                        prefs.display_name = res.data["display_name"]
                        prefs.dark_mode = res.data["dark_mode"]
                        prefs.accent_key = res.data["accent_key"]
                        save_cached_preferences(prefs)
                        ui.notify(res.message, type="positive", position="top")
                        ui.navigate.to("/personalizacion")

                with ui.row().classes("w-full justify-end"):
                    save_app_btn = (
                        ui.button(
                            "Guardar apariencia y perfil",
                            icon="check",
                            on_click=handle_save_appearance,
                        )
                        .props("unelevated no-caps color=primary")
                        .classes("text-white rounded-xl px-5 font-semibold")
                    )

            # --- 2. Presupuesto mensual y Meta de ahorro ---
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-5 sm:p-6 gap-4"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("flag", size="sm", color="primary")
                    with ui.column().classes("gap-0"):
                        ui.label("Tus metas mensuales en colones (₡)").classes(
                            "text-lg font-bold text-slate-900"
                        )
                        ui.label(
                            "Se mostrarán con barras de avance en tu pantalla de Inicio. Déjalas en 0 si no deseas usarlas."
                        ).classes("text-xs text-slate-500")

                def _fmt_num(val: float) -> str:
                    if val <= 0:
                        return ""
                    return f"{int(val)}" if val.is_integer() else f"{val:.2f}"

                with ui.element("div").classes(
                    "w-full grid grid-cols-1 md:grid-cols-2 gap-4"
                ):
                    budget_input = (
                        ui.input(
                            "Tope mensual de gastos",
                            value=_fmt_num(cached.monthly_budget),
                            placeholder="Ej. 350000",
                        )
                        .props("outlined prefix=₡ inputmode=decimal")
                        .classes("w-full")
                    )
                    savings_input = (
                        ui.input(
                            "Meta mensual de ahorro",
                            value=_fmt_num(cached.monthly_savings_goal),
                            placeholder="Ej. 75000",
                        )
                        .props("outlined prefix=₡ inputmode=decimal")
                        .classes("w-full")
                    )

                async def handle_save_goals() -> None:
                    async with run_with_loading(
                        save_goals_btn,
                        idle_label="Guardar mis metas",
                        busy_label="Guardando...",
                    ):
                        res = await save_monthly_goals(
                            uid,
                            budget_raw=budget_input.value,
                            savings_goal_raw=savings_input.value,
                        )
                        if not res.ok or res.data is None:
                            ui.notify(res.message, type="negative", position="top")
                            return

                        prefs: UserPreferences = state["prefs"]
                        prefs.monthly_budget = res.data["monthly_budget"]
                        prefs.monthly_savings_goal = res.data["monthly_savings_goal"]
                        save_cached_preferences(prefs)
                        ui.notify(res.message, type="positive", position="top")

                with ui.row().classes("w-full justify-end"):
                    save_goals_btn = (
                        ui.button(
                            "Guardar mis metas",
                            icon="flag",
                            on_click=handle_save_goals,
                        )
                        .props("unelevated no-caps color=primary")
                        .classes("text-white rounded-xl px-5 font-semibold")
                    )

            # --- 3. Categorías personalizadas ---
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-5 sm:p-6 gap-4"
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("category", size="sm", color="primary")
                    with ui.column().classes("gap-0"):
                        ui.label("Tus categorías personalizadas").classes(
                            "text-lg font-bold text-slate-900"
                        )
                        ui.label(
                            "Crea categorías propias para que aparezcan al registrar gastos, pagos fijos o entradas."
                        ).classes("text-xs text-slate-500")

                with ui.tabs().classes("w-full") as cat_tabs:
                    exp_tab = ui.tab("expense", label="Categorías de gastos").props(
                        "no-caps"
                    )
                    inc_tab = ui.tab("income", label="Categorías de entradas").props(
                        "no-caps"
                    )

                def on_cat_tab(e: Any) -> None:
                    state["cat_kind"] = str(e.value or "expense")
                    render_custom_categories_list()

                cat_tabs.on_value_change(on_cat_tab)
                cat_tabs.set_value(exp_tab)

                # Formulario para crear nueva categoría con selector visual de ícono
                with ui.column().classes(
                    "w-full rounded-2xl bg-slate-50 border border-slate-200/80 p-4 gap-3"
                ):
                    ui.label("Agregar nueva categoría").classes(
                        "text-sm font-bold text-slate-800"
                    )
                    new_cat_input = (
                        ui.input(
                            "Nombre de la categoría",
                            placeholder="Ej. Mascotas, Cafeterías, Beca, Viajes...",
                        )
                        .props("outlined dense maxlength=36")
                        .classes("w-full mc-surface rounded-xl")
                    )

                    ui.label("Elige un ícono").classes(
                        "text-xs font-semibold text-slate-600"
                    )
                    icons_grid = ui.row().classes("w-full gap-2 flex-wrap")

                    def render_icon_picker() -> None:
                        icons_grid.clear()
                        with icons_grid:
                            for ic_name, ic_hint in CUSTOM_CATEGORY_ICONS:
                                active_ic = state["selected_icon"] == ic_name
                                cls = (
                                    "border-2 border-emerald-600 bg-emerald-50 text-emerald-700"
                                    if active_ic
                                    else "border border-slate-200 mc-surface text-slate-600"
                                )

                                def select_ic(name: str = ic_name) -> None:
                                    state["selected_icon"] = name
                                    render_icon_picker()

                                ui.button(
                                    icon=ic_name,
                                    on_click=select_ic,
                                ).props("flat dense").classes(
                                    f"w-10 h-10 rounded-xl {cls}"
                                ).tooltip(ic_hint)

                    render_icon_picker()

                    async def handle_add_category() -> None:
                        async with run_with_loading(
                            add_cat_btn,
                            idle_label="Agregar categoría",
                            busy_label="Agregando...",
                        ):
                            prefs: UserPreferences = state["prefs"]
                            kind = state["cat_kind"]
                            res = await add_custom_category(
                                uid,
                                kind=kind,
                                name=new_cat_input.value or "",
                                icon=state["selected_icon"],
                                current_prefs=prefs,
                            )
                            if not res.ok or res.data is None:
                                ui.notify(res.message, type="negative", position="top")
                                return

                            if kind == "income":
                                prefs.custom_income_categories = res.data
                            else:
                                prefs.custom_expense_categories = res.data
                            save_cached_preferences(prefs)
                            new_cat_input.set_value("")
                            ui.notify(res.message, type="positive", position="top")
                            render_custom_categories_list()

                    new_cat_input.on("keydown.enter", handle_add_category)

                    with ui.row().classes("w-full justify-end"):
                        add_cat_btn = (
                            ui.button(
                                "Agregar categoría",
                                icon="add",
                                on_click=handle_add_category,
                            )
                            .props("unelevated no-caps color=primary")
                            .classes("text-white rounded-xl px-4 font-semibold")
                        )

                categories_list_box = ui.column().classes("w-full gap-3")

                async def handle_remove_cat(cat_name: str) -> None:
                    prefs: UserPreferences = state["prefs"]
                    kind = state["cat_kind"]
                    res = await remove_custom_category(
                        uid,
                        kind=kind,
                        category_name=cat_name,
                        current_prefs=prefs,
                    )
                    if not res.ok or res.data is None:
                        ui.notify(res.message, type="negative", position="top")
                        return

                    if kind == "income":
                        prefs.custom_income_categories = res.data
                    else:
                        prefs.custom_expense_categories = res.data
                    save_cached_preferences(prefs)
                    ui.notify(res.message, type="info", position="top")
                    render_custom_categories_list()

                def render_custom_categories_list() -> None:
                    prefs: UserPreferences = state["prefs"]
                    kind = state["cat_kind"]
                    custom_items = (
                        prefs.custom_income_categories
                        if kind == "income"
                        else prefs.custom_expense_categories
                    )
                    base_items = (
                        INCOME_CATEGORIES if kind == "income" else EXPENSE_CATEGORIES
                    )

                    categories_list_box.clear()
                    with categories_list_box:
                        ui.label("Creadas por ti").classes(
                            "text-xs font-bold uppercase tracking-wide text-slate-500"
                        )
                        if not custom_items:
                            ui.label(
                                "Aún no has agregado categorías propias en esta sección."
                            ).classes("text-sm text-slate-500")
                        else:
                            with ui.row().classes("w-full gap-2 flex-wrap"):
                                for c in custom_items:
                                    with ui.row().classes(
                                        "items-center gap-1.5 rounded-xl border border-slate-200 "
                                        "mc-surface px-3 py-1.5 shadow-sm"
                                    ):
                                        ui.icon(c.icon, size="xs", color="primary")
                                        ui.label(c.name).classes(
                                            "text-sm font-medium text-slate-800"
                                        )
                                        ui.button(
                                            icon="close",
                                            on_click=lambda nm=c.name: handle_remove_cat(
                                                nm
                                            ),
                                        ).props("flat round dense size=xs").classes(
                                            "text-slate-400 hover:text-rose-600 ml-1"
                                        ).tooltip("Quitar categoría")

                        ui.label("Categorías incluidas por defecto").classes(
                            "text-xs font-bold uppercase tracking-wide text-slate-500 mt-2"
                        )
                        with ui.row().classes("w-full gap-2 flex-wrap"):
                            for b in base_items:
                                with ui.row().classes(
                                    "items-center gap-1.5 rounded-xl bg-slate-100 px-3 py-1.5"
                                ):
                                    ui.icon(b.icon, size="xs").classes("text-slate-500")
                                    ui.label(b.name).classes(
                                        "text-xs font-medium text-slate-700"
                                    )

                render_custom_categories_list()

        # Sincronización fresca al abrir la página
        async def sync_latest_prefs() -> None:
            res = await load_user_preferences(uid)
            if res.ok and res.data is not None:
                fresh = res.data
                if not fresh.display_name:
                    fresh.display_name = user.name
                state["prefs"] = fresh
                state["selected_accent"] = fresh.accent_key
                save_cached_preferences(fresh)
                name_input.set_value(fresh.display_name)
                dark_switch.set_value(fresh.dark_mode)
                budget_input.set_value(
                    ""
                    if fresh.monthly_budget <= 0
                    else (
                        f"{int(fresh.monthly_budget)}"
                        if fresh.monthly_budget.is_integer()
                        else f"{fresh.monthly_budget:.2f}"
                    )
                )
                savings_input.set_value(
                    ""
                    if fresh.monthly_savings_goal <= 0
                    else (
                        f"{int(fresh.monthly_savings_goal)}"
                        if fresh.monthly_savings_goal.is_integer()
                        else f"{fresh.monthly_savings_goal:.2f}"
                    )
                )
                render_swatches()
                render_custom_categories_list()

        ui.timer(0.05, sync_latest_prefs, once=True)
