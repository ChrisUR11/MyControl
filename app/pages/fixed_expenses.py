"""Página de Gastos fijos mensuales ('/gastos-fijos')."""

from __future__ import annotations

import asyncio
from typing import Any, Optional

from fastapi.responses import RedirectResponse
from nicegui import ui

from app.services.categories import PAYMENT_METHODS
from app.services.exchange_rate_service import (
    ExchangeRateQuote,
    get_cached_usd_rate,
    get_hacienda_usd_rate,
)
from app.services.preferences_service import (
    UserPreferences,
    merge_categories,
    resolve_category_icon,
)
from app.services.fixed_expense_service import (
    FixedExpense,
    FixedExpenseMonthStatus,
    build_fixed_month_report,
    create_fixed_expense,
    delete_fixed_expense,
    list_fixed_expenses,
    record_fixed_payment,
    set_fixed_expense_active,
    undo_fixed_payment,
    update_fixed_expense,
)
from app.services.transaction_service import (
    list_month_transactions,
    parse_money_amount,
)
from app.ui.layout import app_layout
from app.ui.loading import run_with_loading
from app.ui.session import (
    get_cached_preferences,
    get_current_user,
    redirect_if_unauthenticated,
)
from app.utils.dates import (
    current_month_key,
    format_month_label,
    format_short_date,
    shift_month_key,
    today_iso,
)
from app.utils.formatting import format_crc, format_usd


def register_fixed_expenses_page() -> None:
    """Registra la ruta protegida '/gastos-fijos'."""

    @ui.page("/gastos-fijos")
    def fixed_expenses_page(nuevo: int = 0) -> Optional[RedirectResponse]:
        redirect = redirect_if_unauthenticated()
        if redirect is not None:
            return redirect

        user = get_current_user()
        assert user is not None
        uid = user.uid

        prefs = get_cached_preferences()
        categories = [c.name for c in merge_categories("expense", prefs)]

        state: dict[str, Any] = {
            "month_key": current_month_key(),
            "fixed_items": [],
            "month_txs": [],
            "loading": True,
            "error": "",
            "editing_item": None,
            "paying_status": None,
            "deleting_item": None,
            "undoing_status": None,
            "usd_quote": get_cached_usd_rate(),
        }

        with app_layout("Gastos fijos", "/gastos-fijos"):
            # --- Diálogo Crear / Editar plantilla de gasto fijo ---
            with ui.dialog() as form_dialog, ui.card().classes(
                "w-full max-w-md rounded-2xl p-6 gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    form_title = ui.label("Nuevo gasto fijo").classes(
                        "text-lg font-bold text-slate-900"
                    )
                    fixed_curr_toggle = ui.toggle(
                        {"CRC": "₡ Colones", "USD": "$ Dólares"},
                        value="CRC",
                    ).props("no-caps dense unelevated color=primary toggle-color=primary")
                form_err_box = ui.row().classes(
                    "w-full items-center gap-2 rounded-xl px-3 py-2 text-sm "
                    "bg-rose-50 text-rose-700 border border-rose-200 hidden"
                )
                with form_err_box:
                    ui.icon("error_outline", size="xs")
                    form_err_lbl = ui.label("").classes("flex-1")

                name_input = (
                    ui.input(
                        "Nombre del pago fijo",
                        placeholder="Ej. Alquiler, Internet, Luz, Gimnasio...",
                    )
                    .props("outlined maxlength=80")
                    .classes("w-full")
                )
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 sm:grid-cols-12 gap-3"
                ):
                    amount_input = (
                        ui.input("Monto mensual", placeholder="Ej. 18500")
                        .props("outlined prefix=₡ inputmode=decimal")
                        .classes("sm:col-span-7 w-full")
                    )
                    due_day_input = (
                        ui.input("Día de pago (1-31)", value="15")
                        .props("outlined type=number min=1 max=31")
                        .classes("sm:col-span-5 w-full")
                    )
                fixed_usd_hint = ui.label("").classes(
                    "text-xs text-emerald-700 font-medium hidden"
                )
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 sm:grid-cols-2 gap-3"
                ):
                    cat_select = (
                        ui.select(
                            options=categories,
                            value="Vivienda y servicios"
                            if "Vivienda y servicios" in categories
                            else categories[0],
                            label="Categoría",
                        )
                        .props("outlined")
                        .classes("w-full")
                    )
                    method_select = (
                        ui.select(
                            options=PAYMENT_METHODS,
                            value=PAYMENT_METHODS[0],
                            label="Medio habitual",
                        )
                        .props("outlined")
                        .classes("w-full")
                    )
                notes_input = (
                    ui.input(
                        "Nota opcional",
                        placeholder="Ej. Contrato a nombre mío",
                    )
                    .props("outlined maxlength=120")
                    .classes("w-full")
                )

                def update_fixed_curr_ui() -> None:
                    is_usd = str(fixed_curr_toggle.value or "CRC") == "USD"
                    if not is_usd:
                        amount_input.props('prefix=₡ placeholder="Ej. 18500"')
                        fixed_usd_hint.classes(add="hidden")
                        return

                    amount_input.props('prefix=$ placeholder="Ej. 1.00 o 9.99"')
                    fixed_usd_hint.classes(remove="hidden")
                    q: Optional[ExchangeRateQuote] = state["usd_quote"]
                    if q is None:
                        fixed_usd_hint.set_text(
                            "Se convertirá automáticamente según el tipo de cambio oficial de Hacienda."
                        )
                    else:
                        val, err = parse_money_amount(amount_input.value, "USD")
                        if err is None and val is not None:
                            fixed_usd_hint.set_text(
                                f"Equivalente hoy en Hacienda (Venta ₡{q.sell:,.2f}): {format_crc(val * q.sell)}"
                            )
                        else:
                            fixed_usd_hint.set_text(
                                f"Tipo de cambio Venta Hacienda hoy: ₡{q.sell:,.2f} por cada $1"
                            )

                async def on_fixed_curr_change(_: Any = None) -> None:
                    update_fixed_curr_ui()
                    if str(fixed_curr_toggle.value or "CRC") == "USD" and state["usd_quote"] is None:
                        q = await get_hacienda_usd_rate()
                        if q is not None:
                            state["usd_quote"] = q
                            update_fixed_curr_ui()

                fixed_curr_toggle.on_value_change(on_fixed_curr_change)
                amount_input.on_value_change(lambda _: update_fixed_curr_ui())

                def open_create_dialog() -> None:
                    state["editing_item"] = None
                    form_title.set_text("Nuevo gasto fijo")
                    save_fixed_btn.set_text("Guardar gasto fijo")
                    name_input.set_value("")
                    fixed_curr_toggle.set_value("CRC")
                    amount_input.set_value("")
                    update_fixed_curr_ui()
                    due_day_input.set_value("15")
                    cat_select.set_value(
                        "Vivienda y servicios"
                        if "Vivienda y servicios" in categories
                        else categories[0]
                    )
                    method_select.set_value(PAYMENT_METHODS[0])
                    notes_input.set_value("")
                    form_err_box.classes(add="hidden")
                    form_dialog.open()

                def open_edit_dialog(item: FixedExpense) -> None:
                    state["editing_item"] = item
                    form_title.set_text("Editar gasto fijo")
                    save_fixed_btn.set_text("Guardar cambios")
                    name_input.set_value(item.name)
                    is_usd = item.currency == "USD" and item.original_amount > 0
                    fixed_curr_toggle.set_value("USD" if is_usd else "CRC")
                    base_amt = item.original_amount if is_usd else item.amount
                    amt_str = (
                        f"{base_amt:.2f}"
                        if is_usd or not float(base_amt).is_integer()
                        else f"{int(base_amt)}"
                    )
                    amount_input.set_value(amt_str)
                    update_fixed_curr_ui()
                    due_day_input.set_value(str(item.due_day))
                    cat_select.set_value(
                        item.category
                        if item.category in categories
                        else categories[0]
                    )
                    method_select.set_value(
                        item.payment_method
                        if item.payment_method in PAYMENT_METHODS
                        else PAYMENT_METHODS[0]
                    )
                    notes_input.set_value(item.notes)
                    form_err_box.classes(add="hidden")
                    form_dialog.open()

                async def handle_save_fixed() -> None:
                    form_err_box.classes(add="hidden")
                    editing: Optional[FixedExpense] = state["editing_item"]
                    sel_curr = str(fixed_curr_toggle.value or "CRC")
                    idle_txt = (
                        "Guardar cambios" if editing else "Guardar gasto fijo"
                    )

                    async with run_with_loading(
                        save_fixed_btn,
                        idle_label=idle_txt,
                        busy_label="Guardando...",
                    ):
                        if editing is not None:
                            res = await update_fixed_expense(
                                uid,
                                editing.id,
                                name=name_input.value or "",
                                amount_raw=amount_input.value,
                                category=cat_select.value or "",
                                payment_method=method_select.value or "",
                                due_day_raw=due_day_input.value,
                                notes=notes_input.value or "",
                                active=editing.active,
                                currency=sel_curr,
                            )
                        else:
                            res = await create_fixed_expense(
                                uid,
                                name=name_input.value or "",
                                amount_raw=amount_input.value,
                                category=cat_select.value or "",
                                payment_method=method_select.value or "",
                                due_day_raw=due_day_input.value,
                                notes=notes_input.value or "",
                                active=True,
                                currency=sel_curr,
                            )

                        if not res.ok:
                            form_err_lbl.set_text(res.message)
                            form_err_box.classes(remove="hidden")
                            return

                        ui.notify(res.message, type="positive", position="top")
                        form_dialog.close()
                        await reload_data()

                with ui.row().classes("w-full justify-end gap-2 mt-2"):
                    ui.button("Cancelar", on_click=form_dialog.close).props(
                        "flat no-caps"
                    ).classes("text-slate-600 rounded-xl")
                    save_fixed_btn = (
                        ui.button("Guardar gasto fijo", on_click=handle_save_fixed)
                        .props("unelevated no-caps color=primary")
                        .classes("text-white rounded-xl px-5 font-semibold")
                    )

            # --- Diálogo para Registrar Pago del mes (crea el gasto real automáticamente) ---
            with ui.dialog() as pay_dialog, ui.card().classes(
                "w-full max-w-md rounded-2xl p-6 gap-3"
            ):
                with ui.row().classes("w-full items-center justify-between gap-2"):
                    pay_title = ui.label("Registrar pago").classes(
                        "text-lg font-bold text-slate-900"
                    )
                    pay_curr_toggle = ui.toggle(
                        {"CRC": "₡ Colones", "USD": "$ Dólares"},
                        value="CRC",
                    ).props("no-caps dense unelevated color=primary toggle-color=primary")
                ui.label(
                    "Al confirmar, este pago se sumará automáticamente a tus gastos del mes."
                ).classes("text-xs text-slate-500")

                pay_err_box = ui.row().classes(
                    "w-full items-center gap-2 rounded-xl px-3 py-2 text-sm "
                    "bg-rose-50 text-rose-700 border border-rose-200 hidden"
                )
                with pay_err_box:
                    ui.icon("error_outline", size="xs")
                    pay_err_lbl = ui.label("").classes("flex-1")

                pay_amount_input = (
                    ui.input("Monto pagado", placeholder="Ej. 18500")
                    .props("outlined prefix=₡ inputmode=decimal")
                    .classes("w-full")
                )
                pay_usd_hint = ui.label("").classes(
                    "text-xs text-emerald-700 font-medium hidden"
                )
                with ui.element("div").classes(
                    "w-full grid grid-cols-1 sm:grid-cols-2 gap-3"
                ):
                    pay_method_select = (
                        ui.select(
                            options=PAYMENT_METHODS,
                            value=PAYMENT_METHODS[0],
                            label="Medio utilizado",
                        )
                        .props("outlined")
                        .classes("w-full")
                    )
                    pay_date_input = (
                        ui.input("Fecha del pago", value=today_iso())
                        .props("outlined type=date")
                        .classes("w-full")
                    )
                pay_note_input = (
                    ui.input(
                        "Detalle adicional (opcional)",
                        placeholder="Ej. Recibo vino un poco más alto",
                    )
                    .props("outlined maxlength=80")
                    .classes("w-full")
                )

                def update_pay_curr_ui() -> None:
                    is_usd = str(pay_curr_toggle.value or "CRC") == "USD"
                    if not is_usd:
                        pay_amount_input.props('prefix=₡ placeholder="Ej. 18500"')
                        pay_usd_hint.classes(add="hidden")
                        return
                    pay_amount_input.props('prefix=$ placeholder="Ej. 1.00"')
                    pay_usd_hint.classes(remove="hidden")
                    q: Optional[ExchangeRateQuote] = state["usd_quote"]
                    if q is None:
                        pay_usd_hint.set_text(
                            "Se convertirá con el tipo de cambio Venta de Hacienda al confirmar."
                        )
                    else:
                        val, err = parse_money_amount(pay_amount_input.value, "USD")
                        if err is None and val is not None:
                            pay_usd_hint.set_text(
                                f"Se registrará como {format_crc(val * q.sell)} (Venta Hacienda ₡{q.sell:,.2f})"
                            )
                        else:
                            pay_usd_hint.set_text(
                                f"Venta Hacienda hoy: ₡{q.sell:,.2f} por $1"
                            )

                pay_curr_toggle.on_value_change(lambda _: update_pay_curr_ui())
                pay_amount_input.on_value_change(lambda _: update_pay_curr_ui())

                def open_pay_dialog(st: FixedExpenseMonthStatus) -> None:
                    state["paying_status"] = st
                    pay_title.set_text(f"Pagar «{st.item.name}»")
                    is_usd = st.item.currency == "USD" and st.item.original_amount > 0
                    pay_curr_toggle.set_value("USD" if is_usd else "CRC")
                    base_amt = (
                        st.item.original_amount if is_usd else st.item.amount
                    )
                    amt_str = (
                        f"{base_amt:.2f}"
                        if is_usd or not float(base_amt).is_integer()
                        else f"{int(base_amt)}"
                    )
                    pay_amount_input.set_value(amt_str)
                    update_pay_curr_ui()
                    pay_method_select.set_value(
                        st.item.payment_method
                        if st.item.payment_method in PAYMENT_METHODS
                        else PAYMENT_METHODS[0]
                    )
                    today_str = today_iso()
                    pay_date_input.set_value(
                        today_str
                        if today_str.startswith(state["month_key"])
                        else st.due_date_iso
                    )
                    pay_note_input.set_value("")
                    pay_err_box.classes(add="hidden")
                    pay_dialog.open()

                async def confirm_pay() -> None:
                    st: Optional[FixedExpenseMonthStatus] = state["paying_status"]
                    if st is None:
                        pay_dialog.close()
                        return

                    pay_err_box.classes(add="hidden")
                    async with run_with_loading(
                        confirm_pay_btn,
                        idle_label="Confirmar pago",
                        busy_label="Registrando...",
                    ):
                        res = await record_fixed_payment(
                            uid,
                            st.item,
                            amount_raw=pay_amount_input.value,
                            payment_method=pay_method_select.value or "",
                            tx_date=pay_date_input.value or "",
                            extra_note=pay_note_input.value or "",
                            currency=str(pay_curr_toggle.value or "CRC"),
                        )
                        if not res.ok:
                            pay_err_lbl.set_text(res.message)
                            pay_err_box.classes(remove="hidden")
                            return

                        saved_m = str(pay_date_input.value or "")[:7]
                        if len(saved_m) == 7 and saved_m != state["month_key"]:
                            state["month_key"] = saved_m

                        ui.notify(res.message, type="positive", position="top")
                        pay_dialog.close()
                        await reload_data()

                with ui.row().classes("w-full justify-end gap-2 mt-2"):
                    ui.button("Cancelar", on_click=pay_dialog.close).props(
                        "flat no-caps"
                    ).classes("text-slate-600 rounded-xl")
                    confirm_pay_btn = (
                        ui.button("Confirmar pago", on_click=confirm_pay)
                        .props("unelevated no-caps color=primary")
                        .classes("text-white rounded-xl px-5 font-semibold")
                    )

            # --- Diálogo para Deshacer Pago ---
            with ui.dialog() as undo_dialog, ui.card().classes(
                "w-full max-w-sm rounded-2xl p-6 gap-3"
            ):
                ui.label("¿Deshacer este pago?").classes(
                    "text-lg font-bold text-slate-900"
                )
                undo_lbl = ui.label("").classes("text-sm text-slate-600")

                def open_undo_dialog(st: FixedExpenseMonthStatus) -> None:
                    state["undoing_status"] = st
                    undo_lbl.set_text(
                        f"Se quitará el gasto registrado de «{st.item.name}» en este mes y volverá a aparecer como pendiente."
                    )
                    undo_dialog.open()

                async def handle_undo() -> None:
                    st: Optional[FixedExpenseMonthStatus] = state["undoing_status"]
                    if st is None or st.paid_transaction is None:
                        undo_dialog.close()
                        return
                    async with run_with_loading(
                        confirm_undo_btn,
                        idle_label="Sí, deshacer",
                        busy_label="Deshaciendo...",
                    ):
                        res = await undo_fixed_payment(uid, st.paid_transaction.id)
                        if res.ok:
                            ui.notify(res.message, type="info", position="top")
                            undo_dialog.close()
                            await reload_data()
                        else:
                            ui.notify(res.message, type="negative", position="top")

                with ui.row().classes("w-full justify-end gap-2 mt-2"):
                    ui.button("Cancelar", on_click=undo_dialog.close).props(
                        "flat no-caps"
                    ).classes("text-slate-600 rounded-xl")
                    confirm_undo_btn = (
                        ui.button("Sí, deshacer", on_click=handle_undo)
                        .props("unelevated no-caps color=negative")
                        .classes("text-white rounded-xl px-4 font-semibold")
                    )

            # --- Diálogo para Eliminar plantilla de gasto fijo ---
            with ui.dialog() as delete_dialog, ui.card().classes(
                "w-full max-w-sm rounded-2xl p-6 gap-3"
            ):
                ui.label("¿Eliminar este gasto fijo?").classes(
                    "text-lg font-bold text-slate-900"
                )
                delete_lbl = ui.label("").classes("text-sm text-slate-600")

                def open_delete_dialog(item: FixedExpense) -> None:
                    state["deleting_item"] = item
                    delete_lbl.set_text(
                        f"Dejará de aparecer «{item.name}» en tu lista mensual (los pagos que ya registraste en meses anteriores se conservan)."
                    )
                    delete_dialog.open()

                async def handle_delete_fixed() -> None:
                    item: Optional[FixedExpense] = state["deleting_item"]
                    if item is None:
                        delete_dialog.close()
                        return
                    async with run_with_loading(
                        confirm_del_btn,
                        idle_label="Sí, eliminar",
                        busy_label="Eliminando...",
                    ):
                        res = await delete_fixed_expense(uid, item.id)
                        if res.ok:
                            ui.notify(res.message, type="info", position="top")
                            delete_dialog.close()
                            await reload_data()
                        else:
                            ui.notify(res.message, type="negative", position="top")

                with ui.row().classes("w-full justify-end gap-2 mt-2"):
                    ui.button("Cancelar", on_click=delete_dialog.close).props(
                        "flat no-caps"
                    ).classes("text-slate-600 rounded-xl")
                    confirm_del_btn = (
                        ui.button("Sí, eliminar", on_click=handle_delete_fixed)
                        .props("unelevated no-caps color=negative")
                        .classes("text-white rounded-xl px-4 font-semibold")
                    )

            async def toggle_pause(item: FixedExpense) -> None:
                res = await set_fixed_expense_active(uid, item.id, not item.active)
                if res.ok:
                    ui.notify(res.message, type="info", position="top")
                    await reload_data()
                else:
                    ui.notify(res.message, type="negative", position="top")

            # --- Encabezado principal ---
            with ui.row().classes(
                "w-full items-center justify-between gap-3 flex-wrap"
            ):
                with ui.column().classes("gap-0.5"):
                    ui.label("Gastos fijos mensuales").classes(
                        "text-2xl font-bold text-slate-900"
                    )
                    ui.label(
                        "Organiza tus pagos fijos y márcalos con un toque conforme los cubres."
                    ).classes("text-sm text-slate-500")

                ui.button(
                    "Nuevo gasto fijo",
                    icon="add",
                    on_click=open_create_dialog,
                ).props("unelevated no-caps color=primary").classes(
                    "text-white rounded-xl px-4 py-2 font-semibold shadow-sm"
                )

            # --- Selector de mes + barra de avance mensual ---
            with ui.card().classes(
                "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5 gap-3"
            ):
                with ui.row().classes(
                    "w-full items-center justify-between gap-3 flex-wrap"
                ):
                    with ui.row().classes("items-center gap-1.5"):
                        async def go_prev() -> None:
                            state["month_key"] = shift_month_key(
                                state["month_key"], -1
                            )
                            await reload_month_only()

                        async def go_next() -> None:
                            state["month_key"] = shift_month_key(
                                state["month_key"], 1
                            )
                            await reload_month_only()

                        async def go_today_month() -> None:
                            state["month_key"] = current_month_key()
                            await reload_month_only()

                        ui.button(icon="chevron_left", on_click=go_prev).props(
                            "flat round dense"
                        ).classes("text-slate-600")
                        month_lbl = ui.label(
                            format_month_label(state["month_key"])
                        ).classes(
                            "text-base sm:text-lg font-bold text-slate-900 min-w-[148px] text-center"
                        )
                        ui.button(icon="chevron_right", on_click=go_next).props(
                            "flat round dense"
                        ).classes("text-slate-600")
                        today_btn = (
                            ui.button("Mes actual", on_click=go_today_month)
                            .props("flat dense no-caps")
                            .classes("text-xs text-emerald-700 ml-1 hidden")
                        )

                    progress_txt_lbl = ui.label("0 de 0 cubiertos").classes(
                        "text-xs sm:text-sm font-semibold text-slate-600"
                    )

                progress_bar_fill = ui.linear_progress(
                    value=0, show_value=False
                ).props("rounded size=8px color=primary track-color=grey-3")

            # --- 3 tarjetas KPI de gastos fijos ---
            with ui.element("div").classes(
                "w-full grid grid-cols-1 sm:grid-cols-3 gap-4"
            ):
                committed_lbl, committed_sub = _small_kpi(
                    "Compromiso mensual",
                    format_crc(0),
                    "0 pagos activos",
                    "event_repeat",
                    "text-slate-900",
                    "bg-slate-100",
                )
                paid_lbl, paid_sub = _small_kpi(
                    "Ya cubierto",
                    format_crc(0),
                    "0 pagados",
                    "task_alt",
                    "text-emerald-700",
                    "bg-emerald-50",
                )
                pending_lbl, pending_sub = _small_kpi(
                    "Falta por cubrir",
                    format_crc(0),
                    "0 pendientes",
                    "schedule",
                    "text-amber-700",
                    "bg-amber-50",
                )

            # --- Lista de gastos fijos ---
            list_container = ui.column().classes("w-full gap-3")

        def render_view() -> None:
            month_lbl.set_text(format_month_label(state["month_key"]))
            if state["month_key"] == current_month_key():
                today_btn.classes(add="hidden")
            else:
                today_btn.classes(remove="hidden")

            q_obj: Optional[ExchangeRateQuote] = state["usd_quote"]
            statuses, overview = build_fixed_month_report(
                state["fixed_items"],
                state["month_txs"],
                state["month_key"],
                usd_sell_rate=q_obj.sell if q_obj else None,
            )

            committed_lbl.set_text(format_crc(overview.total_committed))
            act_w = "pago activo" if overview.active_count == 1 else "pagos activos"
            committed_sub.set_text(f"{overview.active_count} {act_w}")

            paid_lbl.set_text(format_crc(overview.total_paid_actual))
            paid_w = "pagado" if overview.paid_count == 1 else "pagados"
            paid_sub.set_text(f"{overview.paid_count} {paid_w} este mes")

            pending_lbl.set_text(format_crc(overview.total_pending))
            if overview.active_count > 0 and overview.pending_count == 0:
                pending_sub.set_text("¡Todo cubierto este mes!")
            else:
                pend_w = "pendiente" if overview.pending_count == 1 else "pendientes"
                pending_sub.set_text(f"{overview.pending_count} {pend_w}")

            ratio = (
                overview.paid_count / overview.active_count
                if overview.active_count > 0
                else 0.0
            )
            progress_bar_fill.set_value(ratio)
            progress_txt_lbl.set_text(
                f"{overview.paid_count} de {overview.active_count} pagos cubiertos"
            )

            list_container.clear()
            with list_container:
                if state["loading"]:
                    with ui.card().classes(
                        "w-full rounded-2xl border border-slate-100 p-8 items-center gap-2"
                    ):
                        ui.spinner(size="2rem", color="primary")
                        ui.label("Cargando tus gastos fijos...").classes(
                            "text-sm text-slate-500"
                        )
                    return

                if state["error"]:
                    with ui.card().classes(
                        "w-full rounded-2xl border border-rose-200 bg-rose-50 p-5 gap-2"
                    ):
                        ui.label(state["error"]).classes("text-sm text-rose-700")
                        ui.button(
                            "Intentar de nuevo",
                            icon="refresh",
                            on_click=reload_data,
                        ).props("flat dense no-caps").classes("text-rose-700 w-fit")
                    return

                if not statuses:
                    with ui.card().classes(
                        "w-full rounded-2xl shadow-sm border border-slate-100 p-8 items-center text-center gap-2"
                    ):
                        with ui.element("div").classes(
                            "p-3.5 rounded-2xl bg-emerald-50"
                        ):
                            ui.icon("event_repeat", size="md").classes(
                                "text-emerald-600"
                            )
                        ui.label("Aún no tienes gastos fijos registrados").classes(
                            "text-base font-semibold text-slate-800 mt-1"
                        )
                        ui.label(
                            "Agrega aquí tus pagos de todos los meses (como alquiler, luz, internet o suscripciones) para saber siempre cuánto debes reservar."
                        ).classes("text-sm text-slate-500 max-w-md")
                        ui.button(
                            "Agregar primer gasto fijo",
                            icon="add",
                            on_click=open_create_dialog,
                        ).props("unelevated no-caps color=primary").classes(
                            "text-white rounded-xl px-4 mt-2"
                        )
                    return

                for st in statuses:
                    _render_fixed_card(
                        st=st,
                        prefs=prefs,
                        on_pay=open_pay_dialog,
                        on_undo=open_undo_dialog,
                        on_edit=open_edit_dialog,
                        on_toggle_pause=toggle_pause,
                        on_delete=open_delete_dialog,
                    )

        async def reload_data() -> None:
            state["loading"] = True
            state["error"] = ""
            render_view()
            fixed_res, tx_res, quote_res = await asyncio.gather(
                list_fixed_expenses(uid),
                list_month_transactions(uid, state["month_key"], kind="expense"),
                get_hacienda_usd_rate(),
            )
            if quote_res is not None:
                state["usd_quote"] = quote_res
            state["loading"] = False
            if not fixed_res.ok:
                state["error"] = fixed_res.message
            elif not tx_res.ok:
                state["error"] = tx_res.message
            else:
                state["fixed_items"] = fixed_res.data or []
                state["month_txs"] = tx_res.data or []
            render_view()

        async def reload_month_only() -> None:
            state["loading"] = True
            render_view()
            tx_res = await list_month_transactions(
                uid, state["month_key"], kind="expense"
            )
            state["loading"] = False
            if tx_res.ok:
                state["month_txs"] = tx_res.data or []
            else:
                state["error"] = tx_res.message
            render_view()

        render_view()

        async def initial_load() -> None:
            await reload_data()
            if nuevo:
                open_create_dialog()

        ui.timer(0.05, initial_load, once=True)


def _small_kpi(
    title: str,
    value: str,
    subtitle: str,
    icon: str,
    value_color: str,
    icon_bg: str,
) -> tuple[ui.label, ui.label]:
    with ui.card().classes("w-full rounded-2xl shadow-sm border border-slate-100 p-4"):
        with ui.row().classes("items-start justify-between w-full no-wrap"):
            with ui.column().classes("gap-0.5 min-w-0"):
                ui.label(title).classes(
                    "text-xs font-medium text-slate-500 uppercase tracking-wide"
                )
                val_lbl = ui.label(value).classes(f"text-2xl font-bold {value_color}")
                sub_lbl = ui.label(subtitle).classes("text-xs text-slate-500")
            with ui.element("div").classes(f"p-2.5 rounded-xl {icon_bg} shrink-0"):
                ui.icon(icon, size="sm").classes(value_color)
    return val_lbl, sub_lbl


def _render_fixed_card(
    *,
    st: FixedExpenseMonthStatus,
    prefs: UserPreferences,
    on_pay: Any,
    on_undo: Any,
    on_edit: Any,
    on_toggle_pause: Any,
    on_delete: Any,
) -> None:
    item = st.item
    icon_name = resolve_category_icon("expense", item.category, prefs)

    badge_styles: dict[str, tuple[str, str]] = {
        "paid": ("bg-emerald-100 text-emerald-800", "check_circle"),
        "overdue": ("bg-rose-100 text-rose-800", "priority_high"),
        "due_today": ("bg-amber-100 text-amber-900", "today"),
        "due_soon": ("bg-amber-50 text-amber-800 border border-amber-200", "schedule"),
        "upcoming": ("bg-slate-100 text-slate-700", "event"),
        "paused": ("bg-slate-100 text-slate-500", "pause_circle"),
    }
    pill_cls, pill_icon = badge_styles.get(st.status, ("bg-slate-100 text-slate-700", "event"))
    is_paused = st.status == "paused"
    is_paid = st.status == "paid"

    card_opacity = "opacity-65" if is_paused else ""
    icon_bg = (
        "bg-emerald-50 text-emerald-600"
        if is_paid
        else ("bg-slate-100 text-slate-500" if is_paused else "bg-rose-50 text-rose-600")
    )

    with ui.card().classes(
        f"w-full rounded-2xl shadow-sm border border-slate-100 px-4 py-4 {card_opacity}"
    ):
        with ui.row().classes(
            "w-full items-center justify-between gap-3 flex-wrap sm:flex-nowrap"
        ):
            # Izquierda: ícono + nombre + detalles
            with ui.row().classes("items-start gap-3 min-w-0 flex-1 no-wrap"):
                with ui.element("div").classes(
                    f"w-11 h-11 rounded-xl {icon_bg} flex items-center justify-center shrink-0 mt-0.5"
                ):
                    ui.icon(icon_name, size="xs")

                with ui.column().classes("gap-1 min-w-0 flex-1"):
                    with ui.row().classes("items-center gap-2 flex-wrap"):
                        ui.label(item.name).classes(
                            "text-base font-bold text-slate-900"
                        )
                        with ui.row().classes(
                            f"items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-semibold {pill_cls}"
                        ):
                            ui.icon(pill_icon, size="13px")
                            ui.label(st.status_label)

                    meta = [
                        f"Día {item.due_day}",
                        item.category,
                        item.payment_method,
                    ]
                    if item.notes:
                        meta.append(item.notes)
                    ui.label(" · ".join(meta)).classes(
                        "text-xs text-slate-500 truncate w-full"
                    )

                    if is_paid and st.paid_transaction is not None:
                        ui.label(
                            f"Cubierto el {format_short_date(st.paid_transaction.tx_date)} por {format_crc(st.paid_transaction.amount)}"
                        ).classes("text-xs text-emerald-700 font-medium")

            # Derecha: monto mensual + acción principal + opciones
            with ui.row().classes(
                "items-center justify-between sm:justify-end gap-2 w-full sm:w-auto pt-2 sm:pt-0 border-t sm:border-t-0 border-slate-100"
            ):
                with ui.column().classes("items-start sm:items-end gap-0 mr-1"):
                    ui.label(format_crc(st.effective_crc_amount)).classes(
                        "text-base sm:text-lg font-bold text-slate-900 leading-tight"
                    )
                    if item.currency == "USD" and item.original_amount > 0:
                        ui.label(f"{format_usd(item.original_amount)} USD").classes(
                            "text-[11px] font-semibold text-emerald-700"
                        )

                if is_paid:
                    ui.button(
                        "Deshacer",
                        icon="undo",
                        on_click=lambda s=st: on_undo(s),
                    ).props("outline dense no-caps").classes(
                        "text-slate-600 rounded-xl px-2.5 text-xs"
                    ).tooltip("Quitar pago de este mes")
                elif not is_paused:
                    ui.button(
                        "Registrar pago",
                        icon="check",
                        on_click=lambda s=st: on_pay(s),
                    ).props("unelevated dense no-caps color=primary").classes(
                        "text-white rounded-xl px-3 py-1 font-semibold text-xs"
                    )

                ui.button(
                    icon="edit",
                    on_click=lambda it=item: on_edit(it),
                ).props("flat round dense size=sm").classes(
                    "text-slate-500 hover:text-slate-800"
                ).tooltip("Editar")

                ui.button(
                    icon="play_arrow" if is_paused else "pause",
                    on_click=lambda it=item: on_toggle_pause(it),
                ).props("flat round dense size=sm").classes(
                    "text-slate-500 hover:text-amber-700"
                ).tooltip("Reactivar" if is_paused else "Pausar temporalmente")

                ui.button(
                    icon="delete_outline",
                    on_click=lambda it=item: on_delete(it),
                ).props("flat round dense size=sm").classes(
                    "text-slate-400 hover:text-rose-600"
                ).tooltip("Eliminar")
