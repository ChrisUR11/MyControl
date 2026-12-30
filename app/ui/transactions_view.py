"""Vista reutilizable e interactiva para gestionar Gastos y Entradas."""

from __future__ import annotations

from typing import Any, Optional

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
from app.services.transaction_service import (
    Transaction,
    TransactionKind,
    create_transaction,
    delete_transaction,
    list_month_transactions,
    parse_money_amount,
    update_transaction,
)
from app.ui.loading import run_with_loading
from app.ui.session import get_cached_preferences
from app.utils.dates import (
    current_month_key,
    format_month_label,
    format_short_date,
    shift_month_key,
    today_iso,
)
from app.utils.export_csv import build_transactions_csv_bytes
from app.utils.formatting import format_crc, format_usd


def render_transactions_section(
    *,
    uid: str,
    kind: TransactionKind,
    open_new_on_load: bool = False,
) -> None:
    """Construye la pantalla completa de Gastos o Entradas para un usuario."""
    is_income = kind == "income"
    singular = "entrada" if is_income else "gasto"
    plural = "entradas" if is_income else "gastos"
    accent_text = "text-emerald-700" if is_income else "text-rose-700"
    accent_bg_soft = "bg-emerald-50" if is_income else "bg-rose-50"
    accent_icon_color = "text-emerald-600" if is_income else "text-rose-600"
    btn_prop_color = "primary" if is_income else "negative"

    prefs = get_cached_preferences()
    categories = [c.name for c in merge_categories(kind, prefs)]

    state: dict[str, Any] = {
        "month_key": current_month_key(),
        "items": [],
        "loading": True,
        "error": "",
        "editing_id": None,
        "deleting_tx": None,
        "usd_quote": get_cached_usd_rate(),
    }

    # --- Diálogo para Crear / Editar movimiento ---
    with ui.dialog() as form_dialog, ui.card().classes(
        "w-full max-w-md rounded-2xl p-6 gap-3"
    ):
        with ui.row().classes("w-full items-center justify-between gap-2"):
            dialog_title = ui.label(f"Registrar {singular}").classes(
                "text-lg font-bold text-slate-900"
            )
            currency_toggle = ui.toggle(
                {"CRC": "₡ Colones", "USD": "$ Dólares"},
                value="CRC",
            ).props("no-caps dense unelevated color=primary toggle-color=primary")

        form_error_box = ui.row().classes(
            "w-full items-center gap-2 rounded-xl px-3 py-2 text-sm "
            "bg-rose-50 text-rose-700 border border-rose-200 hidden"
        )
        with form_error_box:
            ui.icon("error_outline", size="xs")
            form_error_label = ui.label("").classes("flex-1")

        amount_input = (
            ui.input("Monto en colones", placeholder="Ej. 12500")
            .props("outlined prefix=₡ inputmode=decimal")
            .classes("w-full")
        )

        # Recuadro informativo en vivo cuando elige Dólares (tipo de cambio Hacienda)
        usd_info_box = ui.column().classes(
            "w-full rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2.5 gap-0.5 hidden"
        )
        with usd_info_box:
            usd_rate_lbl = ui.label("Consultando tipo de cambio en Hacienda...").classes(
                "text-xs text-emerald-800 font-medium"
            )
            usd_equiv_lbl = ui.label("").classes(
                "text-sm font-bold text-emerald-900"
            )
        category_select = (
            ui.select(
                options=categories,
                value=categories[0],
                label="Categoría",
            )
            .props("outlined")
            .classes("w-full")
        )
        with ui.element("div").classes("w-full grid grid-cols-1 sm:grid-cols-2 gap-3"):
            method_select = (
                ui.select(
                    options=PAYMENT_METHODS,
                    value=PAYMENT_METHODS[0],
                    label="Medio de pago",
                )
                .props("outlined")
                .classes("w-full")
            )
            date_input = (
                ui.input("Fecha", value=today_iso())
                .props("outlined type=date")
                .classes("w-full")
            )
        desc_input = (
            ui.input(
                "Nota o detalle (opcional)",
                placeholder=(
                    "Ej. Pago de quincena"
                    if is_income
                    else "Ej. Compras de la semana"
                ),
            )
            .props("outlined maxlength=120")
            .classes("w-full")
        )

        def update_usd_preview() -> None:
            curr = str(currency_toggle.value or "CRC")
            if curr != "USD":
                usd_info_box.classes(add="hidden")
                amount_input.props(
                    'label="Monto en colones" prefix=₡ placeholder="Ej. 12500"'
                )
                return

            usd_info_box.classes(remove="hidden")
            amount_input.props(
                'label="Monto en dólares" prefix=$ placeholder="Ej. 1.00 o 12.50"'
            )
            quote: Optional[ExchangeRateQuote] = state["usd_quote"]
            if quote is None:
                usd_rate_lbl.set_text(
                    "Consultando tipo de cambio oficial de Hacienda..."
                )
                usd_equiv_lbl.set_text("")
                return

            rate = quote.rate_for_kind(kind)
            usd_rate_lbl.set_text(
                f"Tipo de cambio oficial: {quote.label_for_kind(kind)}"
            )
            val, err = parse_money_amount(amount_input.value, "USD")
            if err is None and val is not None:
                usd_equiv_lbl.set_text(
                    f"Se registrará como: {format_crc(val * rate)}"
                )
            else:
                usd_equiv_lbl.set_text(
                    f"Escribe el monto en dólares para ver su conversión (1 USD = ₡{rate:,.2f})"
                )

        async def on_currency_change(_: Any = None) -> None:
            update_usd_preview()
            if str(currency_toggle.value or "CRC") == "USD" and state["usd_quote"] is None:
                q = await get_hacienda_usd_rate()
                if q is not None:
                    state["usd_quote"] = q
                    update_usd_preview()
                else:
                    usd_rate_lbl.set_text(
                        "Se consultará Hacienda automáticamente al guardar."
                    )

        currency_toggle.on_value_change(on_currency_change)
        amount_input.on_value_change(lambda _: update_usd_preview())

        def show_form_error(msg: str) -> None:
            form_error_label.set_text(msg)
            form_error_box.classes(remove="hidden")

        def open_create_dialog() -> None:
            state["editing_id"] = None
            dialog_title.set_text(
                "Nueva entrada" if is_income else "Nuevo gasto"
            )
            save_btn.set_text(
                "Guardar entrada" if is_income else "Guardar gasto"
            )
            currency_toggle.set_value("CRC")
            amount_input.set_value("")
            update_usd_preview()
            category_select.set_value(categories[0])
            method_select.set_value(PAYMENT_METHODS[0])
            default_date = today_iso()
            if not default_date.startswith(state["month_key"]):
                default_date = f"{state['month_key']}-01"
            date_input.set_value(default_date)
            desc_input.set_value("")
            form_error_box.classes(add="hidden")
            form_dialog.open()

        def open_edit_dialog(tx: Transaction) -> None:
            state["editing_id"] = tx.id
            dialog_title.set_text(f"Editar {singular}")
            save_btn.set_text("Guardar cambios")
            is_usd_tx = tx.original_currency == "USD" and tx.original_amount > 0
            currency_toggle.set_value("USD" if is_usd_tx else "CRC")
            base_num = tx.original_amount if is_usd_tx else tx.amount
            amt_str = (
                f"{base_num:.2f}"
                if is_usd_tx or not float(base_num).is_integer()
                else f"{int(base_num)}"
            )
            amount_input.set_value(amt_str)
            update_usd_preview()
            category_select.set_value(
                tx.category if tx.category in categories else categories[0]
            )
            method_select.set_value(
                tx.payment_method
                if tx.payment_method in PAYMENT_METHODS
                else PAYMENT_METHODS[0]
            )
            date_input.set_value(tx.tx_date or today_iso())
            desc_input.set_value(tx.description)
            form_error_box.classes(add="hidden")
            form_dialog.open()

        async def handle_save() -> None:
            form_error_box.classes(add="hidden")
            editing_id: Optional[str] = state["editing_id"]
            selected_curr = str(currency_toggle.value or "CRC")
            idle_lbl = (
                "Guardar cambios"
                if editing_id
                else ("Guardar entrada" if is_income else "Guardar gasto")
            )

            async with run_with_loading(
                save_btn,
                idle_label=idle_lbl,
                busy_label="Guardando...",
            ):
                if editing_id:
                    res = await update_transaction(
                        uid,
                        editing_id,
                        kind=kind,
                        amount_raw=amount_input.value,
                        category=category_select.value or "",
                        description=desc_input.value or "",
                        payment_method=method_select.value or "",
                        tx_date=date_input.value or "",
                        currency=selected_curr,
                    )
                else:
                    res = await create_transaction(
                        uid,
                        kind=kind,
                        amount_raw=amount_input.value,
                        category=category_select.value or "",
                        description=desc_input.value or "",
                        payment_method=method_select.value or "",
                        tx_date=date_input.value or "",
                        currency=selected_curr,
                    )

                if not res.ok:
                    show_form_error(res.message)
                    return

                # Si la fecha guardada pertenece a otro mes, saltamos a ese mes para verlo
                saved_month = str(date_input.value or "")[:7]
                if len(saved_month) == 7 and saved_month != state["month_key"]:
                    state["month_key"] = saved_month

                ui.notify(res.message, type="positive", position="top")
                form_dialog.close()
                await reload_transactions()

        desc_input.on("keydown.enter", handle_save)
        amount_input.on("keydown.enter", handle_save)

        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Cancelar", on_click=form_dialog.close).props(
                "flat no-caps"
            ).classes("text-slate-600 rounded-xl")
            save_btn = (
                ui.button("Guardar", on_click=handle_save)
                .props(f"unelevated no-caps color={btn_prop_color}")
                .classes("text-white rounded-xl px-5 font-semibold")
            )

    # --- Diálogo de confirmación para Eliminar ---
    with ui.dialog() as delete_dialog, ui.card().classes(
        "w-full max-w-sm rounded-2xl p-6 gap-3"
    ):
        ui.label(f"¿Eliminar este {singular}?").classes(
            "text-lg font-bold text-slate-900"
        )
        delete_summary_lbl = ui.label("").classes("text-sm text-slate-600")

        async def confirm_delete() -> None:
            tx: Optional[Transaction] = state["deleting_tx"]
            if tx is None:
                delete_dialog.close()
                return

            async with run_with_loading(
                confirm_delete_btn,
                idle_label="Sí, eliminar",
                busy_label="Eliminando...",
            ):
                res = await delete_transaction(uid, tx.id)
                if res.ok:
                    ui.notify(res.message, type="info", position="top")
                    delete_dialog.close()
                    await reload_transactions()
                else:
                    ui.notify(res.message, type="negative", position="top")

        with ui.row().classes("w-full justify-end gap-2 mt-2"):
            ui.button("Cancelar", on_click=delete_dialog.close).props(
                "flat no-caps"
            ).classes("text-slate-600 rounded-xl")
            confirm_delete_btn = (
                ui.button("Sí, eliminar", on_click=confirm_delete)
                .props("unelevated no-caps color=negative")
                .classes("text-white rounded-xl px-4 font-semibold")
            )

    def ask_delete(tx: Transaction) -> None:
        state["deleting_tx"] = tx
        title_txt = tx.description or tx.category
        delete_summary_lbl.set_text(
            f"Se quitará «{title_txt}» por {format_crc(tx.amount)} de tu registro."
        )
        delete_dialog.open()

    def handle_export_csv() -> None:
        items: list[Transaction] = state["items"]
        if not items:
            ui.notify(
                f"No hay {plural} en este mes para exportar.",
                type="warning",
                position="top",
            )
            return
        csv_bytes = build_transactions_csv_bytes(items)
        filename = f"mycontrol_{plural}_{state['month_key']}.csv"
        ui.download(csv_bytes, filename)
        ui.notify("Descargando tu archivo para Excel...", type="positive", position="top")

    # --- Encabezado de la sección ---
    with ui.row().classes("w-full items-center justify-between gap-3 flex-wrap"):
        with ui.column().classes("gap-0.5"):
            ui.label(
                "Mis entradas" if is_income else "Mis gastos"
            ).classes("text-2xl font-bold text-slate-900")
            ui.label(
                "Registra tus ingresos y pagos recibidos en colones (₡)."
                if is_income
                else "Lleva el control claro de en qué usas tu dinero día a día."
            ).classes("text-sm text-slate-500")

        with ui.row().classes("items-center gap-2 flex-wrap"):
            if not is_income:
                ui.button(
                    "Gastos fijos",
                    icon="event_repeat",
                    on_click=lambda: ui.navigate.to("/gastos-fijos"),
                ).props("outline no-caps").classes(
                    "text-slate-700 rounded-xl px-3 py-2 text-sm"
                )

            ui.button(
                "Exportar Excel",
                icon="download",
                on_click=handle_export_csv,
            ).props("outline no-caps").classes(
                "text-slate-700 rounded-xl px-3 py-2 text-sm"
            )

            ui.button(
                "Nueva entrada" if is_income else "Nuevo gasto",
                icon="add",
                on_click=open_create_dialog,
            ).props(f"unelevated no-caps color={btn_prop_color}").classes(
                "text-white rounded-xl px-4 py-2 font-semibold shadow-sm"
            )

    # --- Tarjeta de selector de mes + total mensual ---
    with ui.card().classes(
        "w-full rounded-2xl shadow-sm border border-slate-100 p-4 sm:p-5"
    ):
        with ui.row().classes(
            "w-full items-center justify-between gap-4 flex-wrap"
        ):
            # Selector de mes (< Mes Año >)
            with ui.row().classes("items-center gap-1.5"):
                async def go_prev_month() -> None:
                    state["month_key"] = shift_month_key(state["month_key"], -1)
                    await reload_transactions()

                async def go_next_month() -> None:
                    state["month_key"] = shift_month_key(state["month_key"], 1)
                    await reload_transactions()

                async def go_current_month() -> None:
                    state["month_key"] = current_month_key()
                    await reload_transactions()

                ui.button(icon="chevron_left", on_click=go_prev_month).props(
                    "flat round dense"
                ).classes("text-slate-600")
                month_title_lbl = ui.label(
                    format_month_label(state["month_key"])
                ).classes(
                    "text-base sm:text-lg font-bold text-slate-900 min-w-[148px] text-center"
                )
                ui.button(icon="chevron_right", on_click=go_next_month).props(
                    "flat round dense"
                ).classes("text-slate-600")
                today_month_btn = (
                    ui.button("Mes actual", on_click=go_current_month)
                    .props("flat dense no-caps")
                    .classes("text-xs text-emerald-700 ml-1 hidden")
                )

            # Resumen numérico del mes
            with ui.column().classes("items-start sm:items-end gap-0"):
                ui.label(
                    f"Total de {plural} del mes"
                ).classes("text-xs font-medium uppercase tracking-wide text-slate-500")
                total_amount_lbl = ui.label(format_crc(0)).classes(
                    f"text-2xl font-bold {accent_text}"
                )
                count_lbl = ui.label(f"0 {plural}").classes(
                    "text-xs text-slate-500"
                )

    # --- Barra de búsqueda y filtro por categoría ---
    with ui.element("div").classes(
        "w-full grid grid-cols-1 sm:grid-cols-12 gap-3"
    ):
        search_input = (
            ui.input(
                placeholder=f"Buscar {singular} por nota, categoría o medio de pago..."
            )
            .props("outlined dense clearable")
            .classes("sm:col-span-7 w-full mc-surface rounded-xl")
        )
        with search_input.add_slot("prepend"):
            ui.icon("search", size="xs").classes("text-slate-400")

        filter_options = ["Todas las categorías", *categories]
        category_filter = (
            ui.select(
                options=filter_options,
                value="Todas las categorías",
                label="Filtrar por categoría",
            )
            .props("outlined dense")
            .classes("sm:col-span-5 w-full mc-surface rounded-xl")
        )

    # --- Contenedor dinámico de la lista ---
    list_container = ui.column().classes("w-full gap-2.5")

    def render_list() -> None:
        month_title_lbl.set_text(format_month_label(state["month_key"]))
        if state["month_key"] == current_month_key():
            today_month_btn.classes(add="hidden")
        else:
            today_month_btn.classes(remove="hidden")

        all_items: list[Transaction] = state["items"]
        total_month = sum(t.amount for t in all_items)
        total_amount_lbl.set_text(format_crc(total_month))
        count_word = singular if len(all_items) == 1 else plural
        count_lbl.set_text(f"{len(all_items)} {count_word} en este mes")

        list_container.clear()
        with list_container:
            if state["loading"]:
                with ui.card().classes(
                    "w-full rounded-2xl border border-slate-100 p-8 items-center gap-2"
                ):
                    ui.spinner(size="2rem", color="primary")
                    ui.label(f"Cargando tus {plural}...").classes(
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
                        on_click=reload_transactions,
                    ).props("flat dense no-caps").classes("text-rose-700 w-fit")
                return

            if not all_items:
                with ui.card().classes(
                    "w-full rounded-2xl shadow-sm border border-slate-100 p-8 items-center text-center gap-2"
                ):
                    with ui.element("div").classes(
                        f"p-3.5 rounded-2xl {accent_bg_soft}"
                    ):
                        ui.icon(
                            "trending_up" if is_income else "receipt_long",
                            size="md",
                        ).classes(accent_icon_color)
                    ui.label(
                        f"Aún no tienes {plural} en {format_month_label(state['month_key'])}"
                    ).classes("text-base font-semibold text-slate-800 mt-1")
                    ui.label(
                        f"Toca el botón de abajo cuando quieras anotar tu primer {singular}."
                    ).classes("text-sm text-slate-500 max-w-sm")
                    ui.button(
                        f"Registrar primer {singular}",
                        icon="add",
                        on_click=open_create_dialog,
                    ).props(f"unelevated no-caps color={btn_prop_color}").classes(
                        "text-white rounded-xl px-4 mt-2"
                    )
                return

            query = (search_input.value or "").strip().lower()
            selected_cat = category_filter.value or "Todas las categorías"

            filtered = [
                tx
                for tx in all_items
                if (
                    selected_cat == "Todas las categorías"
                    or tx.category == selected_cat
                )
                and (
                    not query
                    or query in tx.description.lower()
                    or query in tx.category.lower()
                    or query in tx.payment_method.lower()
                )
            ]

            if not filtered:
                with ui.card().classes(
                    "w-full rounded-2xl border border-slate-100 p-6 items-center text-center gap-2"
                ):
                    ui.icon("filter_alt_off", size="md").classes("text-slate-400")
                    ui.label(
                        "No encontramos movimientos que coincidan con tu búsqueda."
                    ).classes("text-sm text-slate-600")

                    def reset_filters() -> None:
                        search_input.set_value("")
                        category_filter.set_value("Todas las categorías")
                        render_list()

                    ui.button("Limpiar filtros", on_click=reset_filters).props(
                        "flat dense no-caps"
                    ).classes("text-emerald-700")
                return

            is_filtering = bool(query) or selected_cat != "Todas las categorías"
            if is_filtering:
                filtered_sum = sum(t.amount for t in filtered)
                f_word = singular if len(filtered) == 1 else plural

                def clear_active_filters() -> None:
                    search_input.set_value("")
                    category_filter.set_value("Todas las categorías")
                    render_list()

                with ui.row().classes(
                    "w-full items-center justify-between gap-2 rounded-xl "
                    "mc-surface-muted border border-slate-200 px-3.5 py-2"
                ):
                    ui.label(
                        f"Mostrando {len(filtered)} {f_word} · Subtotal filtrado: {format_crc(filtered_sum)}"
                    ).classes("text-xs sm:text-sm font-semibold text-slate-700")
                    ui.button(
                        "Quitar filtro",
                        icon="close",
                        on_click=clear_active_filters,
                    ).props("flat dense no-caps size=sm").classes("text-slate-500")

            for tx in filtered:
                _render_transaction_card(
                    tx=tx,
                    prefs=prefs,
                    is_income=is_income,
                    accent_bg_soft=accent_bg_soft,
                    accent_icon_color=accent_icon_color,
                    accent_text=accent_text,
                    on_edit=open_edit_dialog,
                    on_delete=ask_delete,
                )

    async def reload_transactions() -> None:
        state["loading"] = True
        state["error"] = ""
        render_list()
        res = await list_month_transactions(uid, state["month_key"], kind=kind)
        state["loading"] = False
        if res.ok and res.data is not None:
            state["items"] = res.data
        else:
            state["items"] = []
            state["error"] = res.message
        render_list()

    search_input.on_value_change(lambda _: render_list())
    category_filter.on_value_change(lambda _: render_list())

    render_list()

    async def initial_load() -> None:
        await reload_transactions()
        if open_new_on_load:
            open_create_dialog()

    ui.timer(0.05, initial_load, once=True)


def _render_transaction_card(
    *,
    tx: Transaction,
    prefs: UserPreferences,
    is_income: bool,
    accent_bg_soft: str,
    accent_icon_color: str,
    accent_text: str,
    on_edit: Any,
    on_delete: Any,
) -> None:
    icon_name = resolve_category_icon(tx.kind, tx.category, prefs)
    title_text = tx.description if tx.description else tx.category
    sign_prefix = "+" if is_income else "-"

    with ui.card().classes(
        "w-full rounded-2xl shadow-sm border border-slate-100 px-4 py-3.5 "
        "hover:border-slate-200 transition-colors"
    ):
        with ui.row().classes("w-full items-center justify-between gap-3 no-wrap"):
            # Izquierda: ícono + detalle
            with ui.row().classes("items-center gap-3 min-w-0 flex-1 no-wrap"):
                with ui.element("div").classes(
                    f"w-10 h-10 rounded-xl {accent_bg_soft} flex items-center justify-center shrink-0"
                ):
                    ui.icon(icon_name, size="xs").classes(accent_icon_color)

                with ui.column().classes("gap-0.5 min-w-0 flex-1"):
                    ui.label(title_text).classes(
                        "text-sm sm:text-base font-semibold text-slate-900 truncate w-full"
                    )
                    subtitle_parts = [format_short_date(tx.tx_date)]
                    if tx.description:
                        subtitle_parts.insert(0, tx.category)
                    subtitle_parts.append(tx.payment_method)
                    if tx.original_currency == "USD" and tx.original_amount > 0:
                        subtitle_parts.append(
                            f"{format_usd(tx.original_amount)} USD (TC ₡{tx.exchange_rate:,.2f})"
                        )
                    ui.label(" · ".join(subtitle_parts)).classes(
                        "text-xs text-slate-500 truncate w-full"
                    )

            # Derecha: monto + botones editar/borrar
            with ui.row().classes("items-center gap-1 sm:gap-2 shrink-0 no-wrap"):
                ui.label(f"{sign_prefix}{format_crc(tx.amount)}").classes(
                    f"text-sm sm:text-base font-bold {accent_text} mr-1"
                )
                ui.button(
                    icon="edit",
                    on_click=lambda t=tx: on_edit(t),
                ).props("flat round dense size=sm").classes(
                    "text-slate-500 hover:text-slate-800"
                ).tooltip("Editar")
                ui.button(
                    icon="delete_outline",
                    on_click=lambda t=tx: on_delete(t),
                ).props("flat round dense size=sm").classes(
                    "text-slate-400 hover:text-rose-600"
                ).tooltip("Eliminar")
